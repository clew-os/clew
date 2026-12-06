# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""The kitchen's message to ONE customer about its recalled or held meals: code gives the facts, the
model writes prose, QA edits and approves. Only the approved text is shown, under that customer's notice.

Each recall notice (one per incident and delivery point) gets its own message, built only from that
notice: the customer's own meals, dishes and portions, delivered or held, and what the customer must do
in each case. The notice lists the same data as a table; the message says what it means for this
customer, in words a school can pass on to parents (a factory to its workers). The model sees no other
customer, no supplier and no complaint text. Its answer is refused (fixed template instead) when it names
a code not in the facts, writes a count not in the facts with the same noun, spells a number out, is empty
or too long, or gets a meal wrong: each meal needs its own part, opened by "<meal> ngày <date>", with every
"<n> suất <dish>" of that meal, and the right action (delivered: the kitchen will recall; held: not
delivered). Code cannot check every sentence's meaning, so QA still reads and approves each message.

Every text keeps the sha256 of the notice content it was written for (its basis). A further lock that
changes the notice changes the basis, so an older text stops showing without any extra step.
"""

import logging
import re
import unicodedata
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.settings import Settings
from app.models.incident import RecallNotice
from app.models.kitchen_and_customers import CustomerOrg, DeliveryPoint
from app.services.customer_message_facts import basis as basis
from app.services.customer_message_facts import build_facts as build_facts
from app.services.customer_message_facts import meal_phrase, statements
from app.services.customer_message_facts import template_message as template_message
from app.services.llm_json import chat_json, number_words, unknown_codes, unknown_counts
from app.services.report_prose import CODE

log = logging.getLogger("clew.customer_message")
DATE = re.compile(r"\d{2}/\d{2}/\d{4}")
# Everyday phrases with a number word in them: "ba mẹ" is parents, "năm học" a school year.
EVERYDAY = re.compile(r"\b(?:ba\s+(?:mẹ|má)|năm\s+(?:học|nay)|nấu\s+chín|chín\s+chắn)\b", re.I)
NOT_DELIVERED = ("không được giao", "không giao", "chưa giao")
# Hard limits grow with the meals: each meal needs its own part with what to do.
WORDS_BASE, WORDS_PER_MEAL, CHARS_BASE, CHARS_PER_MEAL = 80, 70, 500, 450

SYSTEM_PROMPT = (
    "Bạn viết lời nhắn của bếp ăn gửi MỘT khách hàng (trường học hoặc nhà máy) về các suất ăn bị thu hồi hoặc "
    "bị giữ lại, bằng tiếng Việt tự nhiên, lịch sự, ngắn gọn, không dùng markdown. Viết thành lời văn, đừng chép "
    "lại nguyên các dòng DỮ KIỆN. Mở đầu bằng 'Kính gửi' và tên khách hàng trong DỮ KIỆN. Viết mỗi bữa một đoạn "
    "hai đến ba câu, mở đầu đoạn đúng bằng cụm đã cho ở dòng 'Mở đầu các đoạn', và trong đoạn nêu số suất từng "
    "món của bữa đó, số liền với chữ 'suất' và tên món. Bữa đã giao: bếp sẽ đến thu hồi (chưa thu hồi xong, đừng "
    "viết 'đã thu hồi'). Bữa chưa giao: bếp giữ lại và không được giao. Trong đoạn của mỗi bữa, nói gọn các việc "
    "khách cần làm trong DỮ KIỆN, theo người ăn (học sinh hoặc người lao động; với học sinh, gọi cha mẹ là phụ "
    "huynh). Kết thư một câu ngắn, không nhắc lại các bữa. Chỉ dùng thông tin trong DỮ KIỆN: con số viết bằng chữ "
    "số và chép đúng, ngày chép đúng dạng trong DỮ KIỆN; không cộng, không làm tròn, không viết số bằng chữ, không "
    "thêm món, ngày, mã hay sự việc nào khác. Không nêu nguyên nhân, không nêu nhà cung cấp hay khách hàng khác, "
    "không đưa lời khuyên y tế ngoài các việc trong DỮ KIỆN."
)
ANSWER_SCHEMA = {"type": "object", "properties": {"loi_nhan": {"type": "string"}}, "required": ["loi_nhan"]}


def _norm(text: str) -> str:
    """One spelling for comparing Vietnamese text: composed accents, no case."""
    return unicodedata.normalize("NFC", text).casefold()


def _without_known(text: str, facts: dict) -> str:
    """`text` minus the codes, dates and names that are facts, so only counts and stray numbers remain."""
    facts_text = statements(facts)
    known = set(CODE.findall(facts_text)) | set(DATE.findall(facts_text)) | {facts["customer"]}
    known |= {dish for m in facts["meals"] for dish, _ in m["dishes"]}
    for k in sorted(known, key=len, reverse=True):
        text = re.sub(re.escape(k), " ", text, flags=re.I)
    return text


def _meal_parts(text: str, facts: dict) -> dict[str, str] | None:
    """Per meal phrase, the text from each place it is named up to the next meal named; None if one never is."""
    phrases = {_norm(meal_phrase(m)) for m in facts["meals"]}
    starts = sorted((hit.start(), p) for p in phrases for hit in re.finditer(re.escape(p), text))
    if {p for _, p in starts} != phrases:
        return None
    parts: dict[str, str] = defaultdict(str)
    for i, (at, p) in enumerate(starts):
        parts[p] += text[at : starts[i + 1][0] if i + 1 < len(starts) else len(text)] + "\n"
    return parts


def _meal_right(part: str, meals: list[dict]) -> bool:
    """The part names every dish with its portions and says the right thing: recalled or kept, not both."""
    actions = {m["action"] for m in meals}
    recalled, not_delivered = "thu hồi" in part, any(w in part for w in NOT_DELIVERED)
    if "recall" in actions and not recalled:
        return False
    if "hold" in actions and not ("giữ" in part and not_delivered):
        return False
    if (actions == {"recall"} and not_delivered) or (actions == {"hold"} and recalled):
        return False
    return all(_portions_named(part, dish, n) for m in meals for dish, n in m["dishes"])


def _portions_named(part: str, dish: str, n: int) -> bool:
    """'30 suất Canh', or 'Canh có 30 suất' when no other count stands right before the dish: counts
    swapped between two dishes ('25 suất Canh và 30 suất Cơm' for 30 Canh, 25 Cơm) do not pass."""
    dish = re.escape(_norm(dish))
    if re.search(rf"(?<![\d.,]){n} suất {dish}(?!\w)", part):
        return True
    for hit in re.finditer(rf"(?<!\w){dish}(?!\w)", part):
        counted_before = re.search(r"\d\s+suất\s+(?:món\s+)?$", part[: hit.start()])
        if not counted_before and re.match(rf"\W+(?:\w+\W+){{0,2}}{n} suất", part[hit.end() :]):
            return True
    return False


def checked(answer: dict | None, facts: dict) -> str | None:
    """The model's text when it passes every check, else None."""
    text = answer.get("loi_nhan") if isinstance(answer, dict) else None
    if not isinstance(text, str):
        return None
    text = "\n".join(line.strip() for line in text.strip().splitlines() if line.strip())
    meals = len(facts["meals"])
    if not text or len(text) > CHARS_BASE + CHARS_PER_MEAL * meals:
        return None
    if len(text.split()) > WORDS_BASE + WORDS_PER_MEAL * meals:
        return None
    if unknown_codes(text, statements(facts)):
        return None
    parts = _meal_parts(_norm(text), facts)
    if parts is None:
        return None  # a meal left out
    by_phrase: dict[str, list[dict]] = defaultdict(list)
    for m in facts["meals"]:
        by_phrase[_norm(meal_phrase(m))].append(m)
    if not all(_meal_right(parts[p], meals) for p, meals in by_phrase.items()):
        return None
    rest = _without_known(text, facts)
    if unknown_counts(rest, _without_known(statements(facts), facts)) or number_words(EVERYDAY.sub(" ", rest)):
        return None
    return text


def draft_message(facts: dict, s: Settings) -> tuple[str, str]:
    """(text, model): the model's checked prose, or the fixed template with model 'template'."""
    if not facts["meals"]:
        return template_message(facts), "template"
    answer = chat_json(SYSTEM_PROMPT, "DỮ KIỆN:\n" + statements(facts), ANSWER_SCHEMA, s, num_predict=700)
    text = checked(answer, facts)
    if text is None:
        log.warning("customer message: model unavailable or rejected; using the template")
        return template_message(facts), "template"
    return text, s.llm_model


def _whole_word_spans(text: str, name: str) -> list[tuple[int, int]]:
    return [(hit.start(), hit.end()) for hit in re.finditer(rf"(?<!\w){re.escape(name)}(?!\w)", text)]


def other_customer_names(session: Session, notice: RecallNotice, text: str) -> list[str]:
    """Names and point codes of OTHER customers written in `text`: a message goes to one customer only.

    A name counts as written only as whole words, and not where it is part of this customer's own name
    ("Trường DEMO A" inside "Trường DEMO A2" is not another customer; "DP-12" is not "DP-1")."""
    point = session.get(DeliveryPoint, notice.delivery_point_id)
    org = session.get(CustomerOrg, notice.customer_org_id)
    own = {point.name, point.code, org.name}
    text = _norm(text)
    own_spans = [span for name in own if name for span in _whole_word_spans(text, _norm(name))]
    names = {*session.scalars(select(CustomerOrg.name)), *session.scalars(select(DeliveryPoint.name))}
    names |= set(session.scalars(select(DeliveryPoint.code)))
    found = set()
    for name in names - own:
        for start, end in _whole_word_spans(text, _norm(name)) if name else []:
            if not any(a <= start and end <= b for a, b in own_spans):
                found.add(name)
    return sorted(found)


def shown(notice: RecallNotice) -> dict | None:
    """The approved text the customer sees under this notice, only while it was written for the notice as it is."""
    if notice.message_final and notice.message_final_basis == basis(notice.content):
        return {"text": notice.message_final, "approved_at": notice.message_approved_at}
    return None
