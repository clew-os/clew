// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { useState } from "react";
import { Link } from "react-router";
import { useConfirmSuspects } from "../../api/incident-mutations";
import { Badge, Button, Card } from "../../components/ui-primitives";
import { ViolationBanner } from "../../components/violation-banner";
import { NODE_TYPE_LABELS_VI } from "../../lib/labels-vi";
import { type SuspectCandidate, candidateKey, pickedCandidates } from "../../lib/suspect-candidates";
import { LockResultPanel } from "./lock-result-panel";

/** Second step before the irreversible lock: what exactly will be locked, and that only a two-person close lifts it. */
function LockConfirmBox(props: { items: SuspectCandidate[]; lockLots: boolean; busy: boolean; onLock: () => void; onBack: () => void }) {
  return (
    <div role="alertdialog" aria-label="Xác nhận khóa" className="space-y-3 rounded-xl border-2 border-red-600 bg-red-50 p-4">
      <p className="text-lg font-bold text-red-900">Sẽ khóa {props.items.length} đối tượng:</p>
      <ul className="list-disc space-y-1 pl-6 text-lg">
        {props.items.map((c) => (
          <li key={candidateKey(c)}>
            {NODE_TYPE_LABELS_VI[c.type] ?? c.type}: <span className="font-semibold">{c.label}</span>
          </li>
        ))}
      </ul>
      {props.lockLots && <p className="text-lg">Các lô nguyên liệu đã dùng cho mẻ được chọn cũng bị khóa.</p>}
      <p className="text-lg font-semibold text-red-900">
        Mọi chuyến giao chưa xuất có liên quan sẽ bị giữ lại và không bao giờ được xuất. Khóa chỉ được gỡ khi sự cố được đóng bởi hai người.
      </p>
      <div className="flex flex-wrap gap-3">
        <Button variant="danger" busy={props.busy} onClick={props.onLock}>
          Khóa ngay
        </Button>
        <Button variant="secondary" disabled={props.busy} onClick={props.onBack}>
          Quay lại
        </Button>
      </div>
    </div>
  );
}

/** QA picks what is suspected; the server locks it and everything downstream in one transaction. */
export function SuspectConfirmPanel(props: { incidentId: string; candidates: SuspectCandidate[]; closed: boolean; loading?: boolean }) {
  const confirm = useConfirmSuspects();
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [lockLots, setLockLots] = useState(true);
  const [confirming, setConfirming] = useState(false);
  const chosen = pickedCandidates(props.candidates, picked);
  const toggle = (key: string) =>
    setPicked((prev) => {
      const next = new Set(prev);
      if (!next.delete(key)) next.add(key);
      return next;
    });

  function lock() {
    const nodes = chosen.map((c) => ({ type: c.type, id: c.id }));
    confirm.mutate(
      { incidentId: props.incidentId, body: { nodes, lock_lots: lockLots } },
      { onSuccess: () => setPicked(new Set()), onSettled: () => setConfirming(false) },
    );
  }

  return (
    <Card title="Xác nhận nghi vấn và khóa">
      {props.closed ? (
        <p className="text-lg text-slate-700">Sự cố đã đóng, không khóa thêm được.</p>
      ) : props.loading ? (
        <p className="text-lg text-slate-700">Đang tìm nguồn nghi vấn từ các phản ánh...</p>
      ) : props.candidates.length === 0 ? (
        <p className="text-lg text-slate-700">
          Chưa tìm thấy mẻ nào khớp với phản ánh của sự cố này (chưa có chuyến giao cùng điểm, ngày và bữa). Dùng màn hình{" "}
          <Link to="/ops/trace" className="font-semibold text-blue-800 underline">
            Truy vết
          </Link>{" "}
          để tìm nguồn gốc của mẻ bị phản ánh.
        </p>
      ) : (
        <div className="space-y-3">
          <p className="text-lg text-slate-700">Chọn mẻ, lô hoặc nhà cung cấp nghi vấn. Hệ thống sẽ giữ lại mọi chuyến giao chưa xuất có liên quan.</p>
          <ul className="space-y-2">
            {props.candidates.map((c) => (
              <li key={candidateKey(c)} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 p-2 pl-3">
                <label className="flex min-h-12 flex-1 items-center gap-3 text-lg">
                  <input
                    type="checkbox"
                    className="size-6"
                    checked={picked.has(candidateKey(c))}
                    disabled={confirming}
                    onChange={() => toggle(candidateKey(c))}
                  />
                  <Badge tone="slate">{NODE_TYPE_LABELS_VI[c.type] ?? c.type}</Badge>
                  <span className="font-semibold">{c.label}</span>
                  {c.locked && <Badge tone="red">Đã khóa</Badge>}
                </label>
                <Link
                  to={`/ops/trace?type=${c.type}&ref=${c.id}&direction=both`}
                  className="flex min-h-11 items-center rounded-lg border border-slate-400 bg-white px-4 text-base font-semibold hover:bg-slate-100"
                >
                  Truy vết
                </Link>
              </li>
            ))}
          </ul>
          <label className="flex min-h-12 items-center gap-3 text-lg font-semibold">
            <input type="checkbox" className="size-6" checked={lockLots} disabled={confirming} onChange={(e) => setLockLots(e.target.checked)} />
            Khóa luôn các lô nguyên liệu đã dùng cho mẻ được chọn
          </label>
          {confirming ? (
            <LockConfirmBox items={chosen} lockLots={lockLots} busy={confirm.isPending} onLock={lock} onBack={() => setConfirming(false)} />
          ) : (
            <Button variant="danger" disabled={chosen.length === 0} onClick={() => setConfirming(true)}>
              Xác nhận nghi vấn và khóa ({chosen.length})
            </Button>
          )}
        </div>
      )}
      <div className="mt-3 space-y-3">
        {confirm.data && <LockResultPanel result={confirm.data} />}
        <ViolationBanner error={confirm.error} />
      </div>
    </Card>
  );
}
