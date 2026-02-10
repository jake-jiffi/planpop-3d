'use client';

import { useState, useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { Upload, FileUp, X, CheckCircle, AlertCircle } from 'lucide-react';

import { cn } from '@/lib/utils';
import { formatFileSize } from '@/lib/utils';

const MAX_FILE_SIZE = 20 * 1024 * 1024; // 20MB
const ACCEPTED_TYPES: Record<string, string[]> = {
  'application/pdf': ['.pdf'],
  'image/png': ['.png'],
  'image/jpeg': ['.jpg', '.jpeg'],
  'image/webp': ['.webp'],
};

type UploadStatus = 'idle' | 'uploading' | 'success' | 'error';

interface DropzoneProps {
  onUpload: (projectId: string) => void;
  className?: string;
}

export function Dropzone({ onUpload, className }: DropzoneProps): JSX.Element {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [status, setStatus] = useState<UploadStatus>('idle');
  const [progress, setProgress] = useState<number>(0);
  const [errorMessage, setErrorMessage] = useState<string>('');

  const clearFile = useCallback((): void => {
    setFile(null);
    setPreview(null);
    setStatus('idle');
    setProgress(0);
    setErrorMessage('');
  }, []);

  const uploadFile = useCallback(
    async (selectedFile: File): Promise<void> => {
      setStatus('uploading');
      setProgress(0);
      setErrorMessage('');

      const formData = new FormData();
      formData.append('file', selectedFile);

      try {
        const xhr = new XMLHttpRequest();

        const uploadPromise = new Promise<string>((resolve, reject) => {
          xhr.upload.addEventListener('progress', (event) => {
            if (event.lengthComputable) {
              const percent = Math.round((event.loaded / event.total) * 100);
              setProgress(percent);
            }
          });

          xhr.addEventListener('load', () => {
            if (xhr.status >= 200 && xhr.status < 300) {
              const response = JSON.parse(xhr.responseText) as { projectId: string };
              resolve(response.projectId);
            } else {
              const errorResponse = JSON.parse(xhr.responseText) as { error?: string };
              reject(new Error(errorResponse.error ?? 'Upload failed'));
            }
          });

          xhr.addEventListener('error', () => {
            reject(new Error('Network error during upload'));
          });

          xhr.addEventListener('abort', () => {
            reject(new Error('Upload was cancelled'));
          });

          xhr.open('POST', '/api/upload');
          xhr.send(formData);
        });

        const projectId = await uploadPromise;
        setStatus('success');
        setProgress(100);
        onUpload(projectId);
      } catch (error) {
        setStatus('error');
        setErrorMessage(
          error instanceof Error ? error.message : 'Upload failed. Check your connection and try again.'
        );
      }
    },
    [onUpload]
  );

  const onDrop = useCallback(
    (acceptedFiles: File[], rejectedFiles: readonly { file: File; errors: readonly { message: string }[] }[]): void => {
      if (rejectedFiles.length > 0) {
        const rejection = rejectedFiles[0];
        const errorMsg = rejection.errors[0]?.message ?? 'Invalid file';
        setErrorMessage(errorMsg);
        setStatus('error');
        return;
      }

      if (acceptedFiles.length > 0) {
        const selected = acceptedFiles[0];
        setFile(selected);
        setErrorMessage('');

        if (selected.type.startsWith('image/')) {
          const objectUrl = URL.createObjectURL(selected);
          setPreview(objectUrl);
        } else {
          setPreview(null);
        }

        void uploadFile(selected);
      }
    },
    [uploadFile]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: ACCEPTED_TYPES,
    maxSize: MAX_FILE_SIZE,
    multiple: false,
  });

  return (
    <div className={cn('w-full', className)}>
      {!file ? (
        <div
          {...getRootProps()}
          className={cn(
            'flex flex-col items-center justify-center rounded-lg border-2 border-dashed p-8 transition-colors cursor-pointer',
            'border-[var(--border)] hover:border-[var(--primary)]',
            isDragActive && 'border-[var(--primary)] bg-[var(--primary)]/5'
          )}
        >
          <input {...getInputProps()} />
          <Upload className="mb-4 h-10 w-10 text-[var(--muted-foreground)]" />
          <p className="mb-1 text-base font-medium text-[var(--foreground)]">
            {isDragActive ? 'Drop it right here' : 'Drag and drop your floor plan here'}
          </p>
          <p className="text-sm text-[var(--muted-foreground)]">
            or click to browse. PDF, PNG, JPG, or WEBP -- up to 20 MB.
          </p>
        </div>
      ) : (
        <div className="rounded-lg border border-[var(--border)] p-4">
          <div className="flex items-start gap-4">
            {/* File preview / icon */}
            <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-md bg-[var(--muted)]">
              {preview ? (
                <img
                  src={preview}
                  alt="File preview"
                  className="h-14 w-14 rounded-md object-cover"
                />
              ) : (
                <FileUp className="h-6 w-6 text-[var(--muted-foreground)]" />
              )}
            </div>

            {/* File info */}
            <div className="flex-1 min-w-0">
              <div className="flex items-center justify-between">
                <p className="truncate text-sm font-medium text-[var(--foreground)]">
                  {file.name}
                </p>
                {status !== 'uploading' && (
                  <button
                    type="button"
                    onClick={clearFile}
                    className="ml-2 rounded-full p-1 hover:bg-[var(--muted)] transition-colors"
                    aria-label="Remove file"
                  >
                    <X className="h-4 w-4 text-[var(--muted-foreground)]" />
                  </button>
                )}
              </div>
              <p className="text-xs text-[var(--muted-foreground)]">
                {formatFileSize(file.size)}
              </p>

              {/* Progress bar */}
              {status === 'uploading' && (
                <div className="mt-2">
                  <div className="h-1.5 w-full rounded-full bg-[var(--muted)]">
                    <div
                      className="h-1.5 rounded-full bg-[var(--primary)] transition-all duration-300"
                      style={{ width: `${progress}%` }}
                    />
                  </div>
                  <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                    Uploading your plan... {progress}%
                  </p>
                </div>
              )}

              {/* Success state */}
              {status === 'success' && (
                <div className="mt-2 flex items-center gap-1 text-green-600">
                  <CheckCircle className="h-4 w-4" />
                  <span className="text-xs">Uploaded -- now set your options below</span>
                </div>
              )}

              {/* Error state */}
              {status === 'error' && (
                <div className="mt-2 flex items-center gap-1 text-[var(--destructive)]">
                  <AlertCircle className="h-4 w-4" />
                  <span className="text-xs">{errorMessage}</span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Error message when no file is selected (rejection errors) */}
      {!file && errorMessage && (
        <div className="mt-2 flex items-center gap-1 text-[var(--destructive)]">
          <AlertCircle className="h-4 w-4" />
          <span className="text-sm">{errorMessage}</span>
        </div>
      )}
    </div>
  );
}
