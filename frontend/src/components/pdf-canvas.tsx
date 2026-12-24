"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Document, Page, pdfjs } from "react-pdf";
import "react-pdf/dist/Page/AnnotationLayer.css";
import "react-pdf/dist/Page/TextLayer.css";

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url,
).toString();

export function PdfCanvas({
  fileUrl,
  initialPage = 1,
  onPageChange,
}: {
  fileUrl: string;
  initialPage?: number;
  onPageChange?: (page: number) => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const [pageCount, setPageCount] = useState(0);
  const [page, setPage] = useState(initialPage);
  const [pageDraft, setPageDraft] = useState(String(initialPage));
  const [width, setWidth] = useState(0);
  const [error, setError] = useState("");

  const goToPage = useCallback(
    (target: number) => {
      if (!pageCount || !Number.isFinite(target)) return;
      const nextPage = Math.min(pageCount, Math.max(1, Math.trunc(target)));
      setPage(nextPage);
      setPageDraft(String(nextPage));
    },
    [pageCount],
  );

  useEffect(() => {
    const element = container.current;
    if (!element) return;
    const observer = new ResizeObserver(() => {
      setWidth(element.clientWidth);
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    setPageDraft(String(page));
  }, [page]);

  useEffect(() => {
    const handleArrowKeys = (event: KeyboardEvent) => {
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      const target = event.target;
      if (
        target instanceof HTMLElement &&
        (target.isContentEditable ||
          target.closest("input, textarea, select, [contenteditable='true']"))
      ) {
        return;
      }
      event.preventDefault();
      goToPage(page + (event.key === "ArrowRight" ? 1 : -1));
    };
    window.addEventListener("keydown", handleArrowKeys);
    return () => window.removeEventListener("keydown", handleArrowKeys);
  }, [goToPage, page]);

  useEffect(() => {
    onPageChange?.(page);
  }, [onPageChange, page]);

  function commitPageDraft() {
    if (pageDraft.trim()) goToPage(Number(pageDraft));
    else setPageDraft(String(page));
  }

  return (
    <div className="pdf-reader">
      <div className="pdf-page-controls">
        <button
          className="button-small"
          disabled={page <= 1}
          onClick={() => goToPage(page - 1)}
        >
          Previous
        </button>
        {pageCount ? (
          <label className="pdf-page-number text-sm text-muted">
            Page
            <input
              className="input"
              aria-label="PDF page number"
              type="number"
              min={1}
              max={pageCount}
              step={1}
              value={pageDraft}
              onChange={(event) => setPageDraft(event.target.value)}
              onBlur={commitPageDraft}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  commitPageDraft();
                  event.currentTarget.blur();
                }
              }}
            />
            of {pageCount}
          </label>
        ) : (
          <span className="text-sm text-muted">Loading PDF...</span>
        )}
        <button
          className="button-small"
          disabled={!pageCount || page >= pageCount}
          onClick={() => goToPage(page + 1)}
        >
          Next
        </button>
      </div>
      {error && <p role="alert" className="error-message p-4">{error}</p>}
      <div ref={container} className="pdf-page-container">
        <Document
          file={fileUrl}
          onLoadSuccess={({ numPages }) => {
            setPageCount(numPages);
            setPage((value) => Math.min(numPages, Math.max(1, value)));
            setError("");
          }}
          onLoadError={() => setError("This PDF could not be opened.")}
          loading={<p className="p-4 text-sm text-muted">Loading PDF...</p>}
        >
          {width > 0 && (
            <Page
              pageNumber={page}
              width={Math.max(240, width - 24)}
              renderAnnotationLayer
              renderTextLayer
            />
          )}
        </Document>
      </div>
    </div>
  );
}
