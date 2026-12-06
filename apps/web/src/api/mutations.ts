// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { type Schemas, unwrap, uploadCompanyFile } from "@clew/api-client";
import { api } from "./api-client-instance";
import { useWrite } from "./use-write";

export const useUploadDocument = () => useWrite((file: File) => uploadCompanyFile(api, file));

export const useCreateReceiving = () =>
  useWrite((body: Schemas["ReceivingIn"]) => unwrap(api.POST("/api/v1/receivings", { body })));

export const useStartBatch = () =>
  useWrite((body: Schemas["BatchIn"]) => unwrap(api.POST("/api/v1/batches", { body })));

export const useAddBatchInput = () =>
  useWrite((v: { batchId: string; body: Schemas["BatchInputIn"] }) =>
    unwrap(api.POST("/api/v1/batches/{batch_id}/inputs", { params: { path: { batch_id: v.batchId } }, body: v.body })),
  );

export const useRemoveBatchInput = () =>
  useWrite((v: { batchId: string; inputId: string }) =>
    unwrap(
      api.DELETE("/api/v1/batches/{batch_id}/inputs/{input_id}", {
        params: { path: { batch_id: v.batchId, input_id: v.inputId } },
      }),
    ),
  );

export const useCancelBatch = () =>
  useWrite((batchId: string) =>
    unwrap(api.POST("/api/v1/batches/{batch_id}/cancel", { params: { path: { batch_id: batchId } } })),
  );

export const useFinishBatch = () =>
  useWrite((v: { batchId: string; body: Schemas["BatchFinishIn"] }) =>
    unwrap(api.POST("/api/v1/batches/{batch_id}/finish", { params: { path: { batch_id: v.batchId } }, body: v.body })),
  );

export const useStoreSample = () =>
  useWrite((body: Schemas["SampleIn"]) => unwrap(api.POST("/api/v1/samples", { body })));

export const useDiscardSample = () =>
  useWrite((sampleId: string) =>
    unwrap(api.POST("/api/v1/samples/{sample_id}/discard", { params: { path: { sample_id: sampleId } } })),
  );

export const useCreateShipment = () =>
  useWrite((body: Schemas["ShipmentIn"]) => unwrap(api.POST("/api/v1/shipments", { body })));

export const useAddShipmentItem = () =>
  useWrite((v: { shipmentId: string; body: Schemas["ShipmentItemIn"] }) =>
    unwrap(
      api.POST("/api/v1/shipments/{shipment_id}/items", {
        params: { path: { shipment_id: v.shipmentId } },
        body: v.body,
      }),
    ),
  );

export const useRemoveShipmentItem = () =>
  useWrite((v: { shipmentId: string; batchId: string }) =>
    unwrap(
      api.DELETE("/api/v1/shipments/{shipment_id}/items/{batch_id}", {
        params: { path: { shipment_id: v.shipmentId, batch_id: v.batchId } },
      }),
    ),
  );

export const useDeleteShipment = () =>
  useWrite((shipmentId: string) =>
    unwrap(api.DELETE("/api/v1/shipments/{shipment_id}", { params: { path: { shipment_id: shipmentId } } })),
  );

export const useRecordPortionCheck = () =>
  useWrite((body: Schemas["PortionCheckIn"]) => unwrap(api.POST("/api/v1/portion-checks", { body })));

export const useDisposeShipment = () =>
  useWrite((v: { shipmentId: string; reason: string }) =>
    unwrap(
      api.POST("/api/v1/shipments/{shipment_id}/dispose", {
        params: { path: { shipment_id: v.shipmentId } },
        body: { reason: v.reason },
      }),
    ),
  );

export const useDispatchShipment = () =>
  useWrite((shipmentId: string) =>
    unwrap(api.POST("/api/v1/shipments/{shipment_id}/dispatch", { params: { path: { shipment_id: shipmentId } } })),
  );
