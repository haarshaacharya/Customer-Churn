import { useRef, useState } from 'react';
import { AlertCircle, CheckCircle2, FileSpreadsheet, UploadCloud } from 'lucide-react';
import { parseCsvText, validateCsvFile } from '../../utils/csvProcessor';
import { Button } from '../ui';

export function CsvUploadZone({ onDatasetUploaded }) {
  const inputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadError, setUploadError] = useState('');
  const [progress, setProgress] = useState(0);
  const [uploadingName, setUploadingName] = useState('');
  const [uploadedInfo, setUploadedInfo] = useState(null);

  const processFile = (file) => {
    setUploadError('');
    setUploadedInfo(null);

    const validation = validateCsvFile(file);
    if (!validation.valid) {
      setUploadError(validation.error);
      return;
    }

    setUploadingName(file.name);
    setProgress(20);

    const reader = new FileReader();
    reader.onload = (event) => {
      try {
        setProgress(65);
        const text = String(event.target?.result || '');
        const parsed = parseCsvText(text);

        setTimeout(() => {
          setProgress(100);
          const customDataset = {
            id: `ds-upload-${Date.now()}`,
            name: file.name.replace(/\.csv$/i, ''),
            description: `Custom uploaded CSV (${parsed.totalRows} rows, ${parsed.headers.length} columns).`,
            fileName: file.name,
            rows: parsed.totalRows,
            columns: parsed.headers.length,
            availableColumns: parsed.headers,
            targetColumn:
              parsed.headers.find((h) => h.toLowerCase().includes('churn')) ||
              parsed.headers[parsed.headers.length - 1],
            churnRate: 0.22,
            uploadedAt: new Date().toISOString().slice(0, 16).replace('T', ' '),
            status: 'Uploaded',
            previewRows: parsed.rows.slice(0, 8),
          };
          setUploadedInfo({
            fileName: file.name,
            rows: parsed.totalRows,
            columns: parsed.headers.length,
          });
          setUploadingName('');
          onDatasetUploaded?.(customDataset);
        }, 250);
      } catch (err) {
        setProgress(0);
        setUploadingName('');
        setUploadError(err?.message || 'Unable to parse CSV file.');
      }
    };
    reader.onerror = () => {
      setProgress(0);
      setUploadingName('');
      setUploadError('Failed to read the selected file.');
    };
    reader.readAsText(file);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) processFile(file);
  };

  return (
    <div className="space-y-3">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-8 text-center transition-colors ${
          isDragging
            ? 'border-[#22C1C3] bg-[#22C1C3]/10'
            : 'border-[#263247] bg-[#0B0F19]/70 hover:border-[#3B82F6]/60'
        }`}
      >
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full border border-[#263247] bg-[#192337] text-[#22C1C3]">
          <UploadCloud className="h-5 w-5" />
        </div>
        <p className="text-sm font-semibold text-[#F1F5F9]">
          Drag and drop your customer CSV here
        </p>
        <p className="mt-1 text-xs text-[#94A3B8]">
          Supports .csv files up to 10 MB with a header row
        </p>
        <input
          ref={inputRef}
          type="file"
          accept=".csv,text/csv"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) processFile(file);
            e.target.value = '';
          }}
        />
        <Button
          type="button"
          variant="secondary"
          size="sm"
          className="mt-4"
          onClick={() => inputRef.current?.click()}
        >
          Browse CSV File
        </Button>
      </div>

      {uploadingName && (
        <div className="rounded-xl border border-[#3B82F6]/30 bg-[#3B82F6]/10 p-3">
          <div className="flex items-center justify-between text-xs font-medium text-[#60A5FA]">
            <span>Uploading {uploadingName}...</span>
            <span className="tabular-nums">{progress}%</span>
          </div>
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[#192337]">
            <div
              className="h-full bg-[#22C1C3] transition-all duration-200"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      )}

      {uploadError && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-[#EF4444]/30 bg-[#EF4444]/10 px-3 py-2.5 text-xs font-medium text-[#F87171]"
        >
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{uploadError}</span>
        </div>
      )}

      {uploadedInfo && (
        <div className="flex items-center gap-2 rounded-xl border border-[#22C55E]/30 bg-[#22C55E]/10 px-3 py-2.5 text-xs font-medium text-[#4ADE80]">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <FileSpreadsheet className="h-4 w-4 shrink-0" />
          <span>
            Loaded <strong>{uploadedInfo.fileName}</strong> ({uploadedInfo.rows}{' '}
            rows, {uploadedInfo.columns} columns)
          </span>
        </div>
      )}
    </div>
  );
}
