import { Copy, ArrowUpRight } from 'lucide-react';
import { useEffect, useState } from 'react';
import type { TrackerState } from '../domain/types';
import { getSalePlatform } from '../lib/analytics';
import { formatDate, formatMoney } from '../lib/format';
import { Modal } from './Modal';
import { PlatformBadge, StatusBadge } from './Badges';

interface SaleDetailsProps {
  id: string | null;
  state: TrackerState;
  onClose: () => void;
  onViewDeliveries: () => void;
}

export function SaleDetails({ id, state, onClose, onViewDeliveries }: SaleDetailsProps) {
  const [copyFeedback, setCopyFeedback] = useState<{ eventId: string; message: string } | null>(null);
  useEffect(() => { setCopyFeedback(null); }, [id]);
  const sale = state.vendas.find((item) => item.id === id);
  const click = sale ? state.cliques.find((item) => item.id === sale.cliqueId) : undefined;
  const events = sale ? state.eventos.filter((item) => item.vendaId === sale.id) : [];
  async function copyId(value: string) {
    try { await navigator.clipboard.writeText(value); setCopyFeedback({ eventId: value, message: 'Identificador copiado.' }); }
    catch { setCopyFeedback({ eventId: value, message: 'Não foi possível copiar. Selecione o identificador e copie manualmente.' }); }
  }

  return <Modal open={Boolean(sale)} title={sale ? `Venda ${sale.id}` : 'Detalhes da venda'} description={sale?.produto} onClose={onClose} className="sale-modal">
    {sale && <>
      <div className="detail-highlight"><div><span className="muted">Valor da venda</span><strong>{formatMoney(sale.valorCentavos)}</strong></div><StatusBadge status={sale.status} /></div>
      <dl className="detail-grid">
        <div className="detail-item"><dt>Cliente de demonstração</dt><dd>{sale.cliente}</dd></div>
        <div className="detail-item"><dt>Data da venda</dt><dd>{formatDate(sale.criadaEm, true)}</dd></div>
        <div className="detail-item"><dt>Origem atribuída</dt><dd><PlatformBadge platform={getSalePlatform(state, sale)} /></dd></div>
        <div className="detail-item"><dt>Identificador do clique</dt><dd className="mono">{click?.identificadorPublicidade ?? 'Sem clique associado'}</dd></div>
      </dl>
      <h3>Eventos e entregas</h3>
      {events.length === 0 && <p className="notice">Esta venda não possui eventos no cenário de demonstração.</p>}
      {events.map((event) => {
        const deliveries = state.entregas.filter((item) => item.eventId === event.eventId);
        return <section key={event.eventId} className="event-item">
          <div className="panel-header"><div><strong>{event.tipo}</strong><p className="muted">{formatDate(event.ocorridoEm, true)}</p></div><span className="inline-count">{deliveries.length} entregas</span></div>
          <div className="event-code"><code>{event.eventId}</code><button type="button" className="icon-btn" onClick={() => void copyId(event.eventId)} aria-label={`Copiar evento ${event.eventId}`}><Copy size={16} /></button></div>
          {copyFeedback?.eventId === event.eventId && <p className="notice" role="status">{copyFeedback.message}</p>}
          <ul className="delivery-list">{deliveries.map((delivery) => {
            const destination = state.destinos.find((item) => item.id === delivery.destinoId);
            return <li className="delivery-list-item" key={delivery.id}><div className="stacked-meta"><strong>{destination?.nome ?? 'Destino indisponível'}</strong><span>{delivery.tentativas} tentativa(s)</span>{delivery.ultimoErro && <span className="delivery-error">{delivery.ultimoErro}</span>}</div><StatusBadge status={delivery.status} /></li>;
          })}</ul>
        </section>;
      })}
      <div className="detail-actions"><button className="btn btn-secondary" onClick={onClose}>Fechar</button><button className="btn btn-primary" onClick={onViewDeliveries}>Acompanhar entregas <ArrowUpRight size={16} /></button></div>
    </>}
  </Modal>;
}
