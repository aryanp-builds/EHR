"use client";

import { useCallback, useRef, useState } from "react";
import { FileText, UploadCloud, X } from "lucide-react";
import { cn, formatBytes } from "@/lib/utils";
import { Button } from "@/components/ui/button";

interface UploadDropzoneProps {
  onFile: (file: File) => void;
  accept?: string;
  maxSizeMb?: number;
  file?: File | null;
  onClear?: () => void;
  disabled?: boolean;
}

export function UploadDropzone({
  onFile, accept, maxSizeMb = 25, file, onClear, disabled,
}: UploadDropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handle = useCallback(
    (f?: File | null) => {
      if (!f) return;
      if (f.size > maxSizeMb * 1024 * 1024) {
        setError(`File exceeds ${maxSizeMb} MB limit`);
        return;
      }
      setError(null);
      onFile(f);
    },
    [maxSizeMb, onFile],
  );

  if (file) {
    return (
      <div className="flex items-center gap-3 rounded-2xl border bg-card p-4">
        <div className="grid h-11 w-11 place-items-center rounded-xl bg-primary/10 text-primary">
          <FileText className="h-5 w-5" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium">{file.name}</p>
          <p className="text-xs text-muted-foreground">
            {formatBytes(file.size)} · {file.type || "file"}
          </p>
        </div>
        {onClear && (
          <Button variant="ghost" size="icon" onClick={onClear} disabled={disabled}>
            <X className="h-4 w-4" />
          </Button>
        )}
      </div>
    );
  }

  return (
    <div>
      <div
        role="button"
        tabIndex={0}
        onClick={() => !disabled && inputRef.current?.click()}
        onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); handle(e.dataTransfer.files?.[0]); }}
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-12 text-center transition-colors",
          dragging ? "border-primary bg-primary/5" : "border-border bg-card/50 hover:border-primary/40",
          disabled && "pointer-events-none opacity-60",
        )}
      >
        <div className="grid h-14 w-14 place-items-center rounded-2xl bg-primary/10 text-primary">
          <UploadCloud className="h-7 w-7" />
        </div>
        <p className="mt-4 text-sm font-semibold">
          Drag &amp; drop your file, or <span className="text-primary">browse</span>
        </p>
        <p className="mt-1 text-xs text-muted-foreground">
          It is encrypted client-side before upload · up to {maxSizeMb} MB
        </p>
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          className="hidden"
          onChange={(e) => handle(e.target.files?.[0])}
        />
      </div>
      {error && <p className="mt-2 text-xs text-destructive">{error}</p>}
    </div>
  );
}
