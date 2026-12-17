import React from 'react';
import { Modal } from '../common/Modal';
import { Button } from '../common/Button';
import { Badge } from '../common/Badge';
import { formatBytes, formatDateTime } from '../../utils/format';
import type { ExportPackage } from '../../types';

interface ExportDetailsProps {
  pkg: ExportPackage | null;
  onClose: () => void;
  onDownload: (pkg: ExportPackage) => void;
}

export const ExportDetails: React.FC<ExportDetailsProps> = ({ pkg, onClose, onDownload }) => {
  if (!pkg) return null;
  const canDownload = pkg.status === 'available' && pkg.file_exists;

  return (
    <Modal
      open={Boolean(pkg)}
      onClose={onClose}
      title="Export Package Metadata"
      subtitle={pkg.filename}
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            Close
          </Button>
          {canDownload && (
            <Button onClick={() => onDownload(pkg)}>Download ZIP</Button>
          )}
        </>
      }
    >
      <dl className="grid grid-cols-2 gap-y-3 text-xs">
        <dt className="text-slate-500">Migration ID</dt>
        <dd className="font-bold text-[#10264D] text-right">{pkg.migration_code}</dd>

        <dt className="text-slate-500">Source Database</dt>
        <dd className="font-bold text-[#10264D] text-right">{pkg.source_name}</dd>

        <dt className="text-slate-500">Package Status</dt>
        <dd className="text-right">
          <Badge variant={pkg.status === 'available' ? 'success' : 'neutral'}>{pkg.status}</Badge>
        </dd>

        <dt className="text-slate-500">Archive Size</dt>
        <dd className="font-bold text-[#10264D] text-right">{formatBytes(pkg.file_size)}</dd>

        <dt className="text-slate-500">Download Count</dt>
        <dd className="font-bold text-[#10264D] text-right">{pkg.download_count}</dd>

        <dt className="text-slate-500">Generated At</dt>
        <dd className="font-semibold text-[#10264D] text-right">{formatDateTime(pkg.created_at)}</dd>

        <dt className="text-slate-500">Expires At</dt>
        <dd className="font-semibold text-[#10264D] text-right">{formatDateTime(pkg.expires_at)}</dd>

        <dt className="text-slate-500 col-span-2 pt-2 border-t border-slate-100">
          SHA-256 Integrity Checksum
        </dt>
        <dd className="col-span-2 font-mono text-[11px] bg-slate-50 p-2.5 rounded-lg break-all text-[#10264D]">
          {pkg.checksum}
        </dd>
      </dl>
    </Modal>
  );
};
