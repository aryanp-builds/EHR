"use client";

import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { api } from "@/lib/api/http";
import { endpoints } from "@/lib/api/endpoints";

export interface DirectoryRecord {
  id: string;
  title: string;
  category: string;
  createdAt: string;
  hasAccess: boolean;
  pending: boolean;
}

export interface DirectoryPatient {
  id: string;
  name: string;
  hospital?: string;
  recordCount: number;
  records: DirectoryRecord[];
}

/** Search patients (and their records) that a clinician can request access to. */
export function useDirectory(query: string) {
  return useQuery({
    queryKey: ["directory", query],
    queryFn: () =>
      api.get<{ items: DirectoryPatient[]; total: number }>(endpoints.directory.patients, {
        params: { query },
      }),
    placeholderData: keepPreviousData,
  });
}
