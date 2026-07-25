"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { recordsService, type UploadRecordInput } from "@/lib/api/services/records.service";
import { qk } from "@/lib/api/query-keys";

export function useRecords(params?: { page?: number; pageSize?: number; patientId?: string; query?: string }) {
  return useQuery({
    queryKey: qk.records.list(params),
    queryFn: () => recordsService.list(params),
  });
}

export function useRecord(id: string) {
  return useQuery({
    queryKey: qk.records.detail(id),
    queryFn: () => recordsService.byId(id),
    enabled: Boolean(id),
  });
}

export function useUploadRecord() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: UploadRecordInput) => recordsService.upload(input),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.records.all }),
  });
}

export function useDiagnoses(id: string) {
  return useQuery({
    queryKey: ["records", "diagnosis", id],
    queryFn: () => recordsService.listDiagnoses(id),
    enabled: Boolean(id),
  });
}

export function useDiagnosisActions(id: string) {
  const qc = useQueryClient();
  const analyze = useMutation({ mutationFn: () => recordsService.analyze(id) });
  const add = useMutation({
    mutationFn: (body: { title?: string; report: string; aiSummary?: string }) =>
      recordsService.addDiagnosis(id, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["records", "diagnosis", id] }),
  });
  return { analyze, add };
}

/** Poll the encrypt -> IPFS -> blockchain pipeline until it settles. */
export function useRecordStatus(id: string, enabled: boolean) {
  return useQuery({
    queryKey: qk.records.status(id),
    queryFn: () => recordsService.status(id),
    enabled: Boolean(id) && enabled,
    refetchInterval: (q) => {
      const d = q.state.data;
      const settled = d && d.encryptionStatus === "encrypted" && d.ipfsStatus === "stored" && d.txStatus === "confirmed";
      return settled ? false : 2000;
    },
  });
}
