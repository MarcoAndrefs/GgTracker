import type { Plataforma, StatusEntrega, StatusVenda } from '../domain/types';
import { PLATFORM_LABELS } from '../lib/format';

export function PlatformBadge({ platform }: { platform: Plataforma | null }) {
  return <span className={`platform-badge platform-${platform ?? 'unknown'}`}>
    <span className="platform-symbol" aria-hidden="true">{platform === 'meta' ? 'M' : platform === 'tiktok' ? 'T' : platform === 'google' ? 'G' : '—'}</span>
    {platform ? PLATFORM_LABELS[platform] : 'Sem atribuição'}
  </span>;
}

const STATUS_LABELS: Record<StatusVenda | StatusEntrega, string> = {
  aprovada: 'Aprovada', pendente: 'Pendente', cancelada: 'Cancelada', enviada: 'Enviada', falha: 'Falha',
};

export function StatusBadge({ status }: { status: StatusVenda | StatusEntrega }) {
  return <span className={`status-badge status-${status}`}><span aria-hidden="true" />{STATUS_LABELS[status]}</span>;
}
