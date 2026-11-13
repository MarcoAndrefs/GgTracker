import { ArrowUpRight } from 'lucide-react';
import type { TrackerState, Venda } from '../domain/types';
import { getSalePlatform } from '../lib/analytics';
import { formatDate, formatMoney } from '../lib/format';
import { PlatformBadge, StatusBadge } from './Badges';

export function SalesTable({ state, sales, onOpenSale }: { state: TrackerState; sales: Venda[]; onOpenSale: (id: string) => void }) {
  return <div className="table-wrap"><table className="data-table sales-table">
    <caption className="sr-only">Vendas, suas origens, valores e situação de pagamento</caption>
    <thead><tr><th scope="col">Venda / produto</th><th scope="col">Origem</th><th scope="col">Valor</th><th scope="col">Status</th><th scope="col">Data</th><th scope="col"><span className="sr-only">Ações</span></th></tr></thead>
    <tbody>{sales.map((sale) => <tr key={sale.id}>
      <td><button className="table-link table-primary" onClick={() => onOpenSale(sale.id)}>{sale.id}</button><span className="table-secondary">{sale.produto}</span></td>
      <td><PlatformBadge platform={getSalePlatform(state, sale)} /></td>
      <td className="table-primary">{formatMoney(sale.valorCentavos)}</td>
      <td><StatusBadge status={sale.status} /></td>
      <td className="muted">{formatDate(sale.criadaEm, true)}</td>
      <td><button type="button" className="icon-btn" onClick={() => onOpenSale(sale.id)} aria-label={`Abrir detalhes da venda ${sale.id}`}><ArrowUpRight size={18} /></button></td>
    </tr>)}</tbody>
  </table></div>;
}
