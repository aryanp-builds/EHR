"use client";

import { useEffect, useState } from "react";
import { FileLock2, Download, Loader2, ShieldAlert, FileText } from "lucide-react";
import { http } from "@/lib/api/http";
import { endpoints } from "@/lib/api/endpoints";
import { Button } from "@/components/ui/button";

type State = "loading" | "text" | "blob" | "denied" | "error";

/**
 * Renders a record's decrypted content by fetching it from our backend with the
 * authenticated client (not a public IPFS gateway — that content is encrypted).
 */
export function RecordPreview({ id, fileName }: { id: string; fileName?: string }) {
  const [state, setState] = useState<State>("loading");
  const [text, setText] = useState("");
  const [url, setUrl] = useState<string | null>(null);
  const [ctype, setCtype] = useState("");

  useEffect(() => {
    let objectUrl: string | null = null;
    let cancelled = false;

    http
      .get(endpoints.records.content(id), { responseType: "blob" })
      .then(async (res) => {
        if (cancelled) return;
        const blob = res.data as Blob;
        const ct = (res.headers["content-type"] as string) || blob.type || "";
        setCtype(ct);
        if (ct.startsWith("text/") || ct.includes("json") || ct.includes("xml")) {
          setText(await blob.text());
          setState("text");
        } else {
          objectUrl = URL.createObjectURL(blob);
          setUrl(objectUrl);
          setState("blob");
        }
      })
      .catch((e: { status?: number }) => {
        if (!cancelled) setState(e?.status === 403 ? "denied" : "error");
      });

    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [id]);

  if (state === "loading")
    return <Centered><Loader2 className="h-5 w-5 animate-spin text-primary" /></Centered>;

  if (state === "denied")
    return (
      <Centered>
        <FileLock2 className="h-8 w-8 text-muted-foreground/60" />
        <p className="mt-3 text-sm font-medium">Encrypted record</p>
        <p className="text-xs text-muted-foreground">You need granted access to view this content.</p>
      </Centered>
    );

  if (state === "error")
    return (
      <Centered>
        <ShieldAlert className="h-8 w-8 text-muted-foreground/60" />
        <p className="mt-3 text-sm">Preview unavailable.</p>
      </Centered>
    );

  if (state === "text")
    return (
      <pre className="max-h-[420px] overflow-auto whitespace-pre-wrap bg-muted/30 p-4 text-sm">{text}</pre>
    );

  // blob
  if (ctype.startsWith("image/"))
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={url!} alt={fileName ?? "record"} className="max-h-[440px] w-full object-contain bg-muted" />;

  if (ctype.includes("pdf"))
    return <iframe title="record" src={url!} className="h-[440px] w-full bg-muted" />;

  return (
    <Centered>
      <FileText className="h-8 w-8 text-muted-foreground/60" />
      <p className="mt-3 text-sm">Preview not available for this file type.</p>
      <Button asChild size="sm" className="mt-3">
        <a href={url!} download={fileName ?? "record"}><Download className="h-4 w-4" /> Download</a>
      </Button>
    </Centered>
  );
}

function Centered({ children }: { children: React.ReactNode }) {
  return <div className="grid h-[280px] place-items-center px-6 text-center">{children}</div>;
}
