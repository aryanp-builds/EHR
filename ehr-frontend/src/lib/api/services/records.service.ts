import { api, http } from "@/lib/api/http";
import { endpoints } from "@/lib/api/endpoints";
import type { Diagnosis, MedicalRecord, Paginated } from "@/types/api";

export interface UploadRecordInput {
  file: File;
  title: string;
  category?: string;
  patientId?: string;
  onProgress?: (percent: number) => void;
}

export const recordsService = {
  list(params?: { page?: number; pageSize?: number; patientId?: string; query?: string }) {
    return api.get<Paginated<MedicalRecord>>(endpoints.records.list, { params });
  },

  byId(id: string) {
    return api.get<MedicalRecord>(endpoints.records.byId(id));
  },

  /** Multipart upload; the backend runs encrypt -> IPFS -> blockchain. */
  async upload({ file, title, category, patientId, onProgress }: UploadRecordInput) {
    const form = new FormData();
    form.append("file", file);
    form.append("title", title);
    if (category) form.append("category", category);
    if (patientId) form.append("patientId", patientId);

    const { data } = await http.post<MedicalRecord>(endpoints.records.upload, form, {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress: (e) => {
        if (onProgress && e.total) onProgress(Math.round((e.loaded / e.total) * 100));
      },
    });
    return data;
  },

  /** Poll the encrypt/IPFS/tx pipeline status for a record. */
  status(id: string) {
    return api.get<MedicalRecord>(endpoints.records.status(id));
  },

  // --- diagnosis-report cycle ------------------------------------------
  /** Run the AI model over a record (returns a suggested analysis summary). */
  analyze(id: string) {
    return api.post<{ summary: string }>(endpoints.records.analyze(id));
  },

  listDiagnoses(id: string) {
    return api.get<Paginated<Diagnosis>>(endpoints.records.diagnosis(id));
  },

  addDiagnosis(id: string, body: { title?: string; report: string; aiSummary?: string }) {
    return api.post<Diagnosis>(endpoints.records.diagnosis(id), body);
  },
};
