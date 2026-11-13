import { useEffect, useRef, useState } from 'react';
import { ArrowDownToLine, ArrowUpRight, ChartNoAxesCombined, Check, ChevronRight, FlaskConical, LayoutDashboard, PackageCheck, Radio, RotateCcw, ShoppingBag, X } from 'lucide-react';
import type { DestinationInput, Page, SalesFilters, TrackerState } from './domain/types';
import { createDemoState } from './data/demo';
import { filterSales } from './lib/analytics';
import { salesToCsv } from './lib/csv';
import { loadTrackerState, persistTrackerState, retryDelivery, saveDestination, toggleDestination } from './services/trackerStore';
import { Modal } from './components/Modal';
import { SaleDetails } from './components/SaleDetails';
import OverviewPage from './pages/OverviewPage';
import SalesPage from './pages/SalesPage';
import DeliveriesPage from './pages/DeliveriesPage';
import DestinationsPage from './pages/DestinationsPage';

const NAV = [
  { id: 'overview' as const, label: 'Visão geral', icon: LayoutDashboard, description: 'Sua operação de vendas, com mais clareza.' },
  { id: 'sales' as const, label: 'Vendas', icon: ShoppingBag, description: 'Acompanhe cada venda e descubra sua origem.' },
  { id: 'deliveries' as const, label: 'Entregas de eventos', icon: PackageCheck, description: 'Veja o caminho dos seus eventos até cada destino.' },
  { id: 'destinations' as const, label: 'Destinos', icon: Radio, description: 'Organize os destinos das suas conversões.' },
];
const DEFAULT_FILTERS: SalesFilters = { periodo: '7dias', plataforma: 'todas', status: 'todos', busca: '' };

function routeFromHash(): Page {
  const candidate = window.location.hash.replace('#', '');
  return NAV.some((page) => page.id === candidate) ? candidate as Page : 'overview';
}

function browserStorage(): Storage | null {
  try { return window.localStorage; } catch { return null; }
}

export default function App() {
  const [initial] = useState(() => loadTrackerState(browserStorage()));
  const [state, setState] = useState(initial.state);
  const stateRef = useRef(state);
  const [storageWarning, setStorageWarning] = useState(initial.warning ?? '');
  const [page, setPage] = useState<Page>(routeFromHash);
  const [filters, setFilters] = useState<SalesFilters>(DEFAULT_FILTERS);
  const [selectedSale, setSelectedSale] = useState<string | null>(null);
  const [resetOpen, setResetOpen] = useState(false);
  const [toast, setToast] = useState<{ message: string; type: 'success' | 'error' } | null>(null);
  const current = NAV.find((item) => item.id === page)!;
  const failedCount = state.entregas.filter((delivery) => delivery.status === 'falha').length;

  useEffect(() => {
    const listener = () => { setPage(routeFromHash()); setSelectedSale(null); };
    window.addEventListener('hashchange', listener);
    return () => window.removeEventListener('hashchange', listener);
  }, []);
  useEffect(() => { document.title = `${current.label} | GG Tracker`; }, [current.label]);
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 5000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  function notify(message: string, type: 'success' | 'error' = 'success') { setToast({ message, type }); }
  function navigate(next: Page) {
    setPage(next); window.location.hash = next; setSelectedSale(null);
    window.scrollTo({ top: 0 });
  }
  function updateState(transform: (currentState: TrackerState) => TrackerState) {
    const next = transform(stateRef.current);
    stateRef.current = next;
    setState(next);
    const storage = browserStorage();
    try {
      if (!storage) throw new Error('Armazenamento indisponível');
      persistTrackerState(next, storage);
      setStorageWarning('');
    } catch {
      setStorageWarning('Não foi possível salvar neste navegador. Suas alterações estão disponíveis apenas nesta sessão.');
    }
  }
  function onSave(input: DestinationInput, id?: string) {
    updateState((currentState) => saveDestination(currentState, input, id));
    notify(id ? 'Destino atualizado na demonstração.' : 'Destino cadastrado na demonstração.');
  }
  function onToggle(id: string) {
    try { updateState((currentState) => toggleDestination(currentState, id)); notify('Situação do destino atualizada.'); }
    catch (error) { notify(error instanceof Error ? error.message : 'Não foi possível atualizar o destino.', 'error'); }
  }
  async function onRetry(id: string) {
    // A pausa sinaliza o estado ocupado da GUI; nenhum pedido externo é enviado.
    await new Promise<void>((resolve) => window.setTimeout(resolve, 300));
    updateState((currentState) => retryDelivery(currentState, id));
    notify('Reenvio simulado concluído. Nenhum evento real foi enviado.');
  }
  function exportSales() {
    const exportFilters = page === 'overview' ? { ...filters, busca: '', status: 'todos' as const } : filters;
    const sales = filterSales(stateRef.current, exportFilters);
    const url = URL.createObjectURL(new Blob([salesToCsv(stateRef.current, sales)], { type: 'text/csv;charset=utf-8;' }));
    const anchor = document.createElement('a'); anchor.href = url; anchor.download = 'gg-tracker-vendas.csv';
    document.body.appendChild(anchor); anchor.click(); anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    notify(`CSV exportado com ${sales.length} venda(s) dos filtros atuais.`);
  }

  return <div className="app-shell">
    <a href="#main-content" className="skip-link" onClick={(event) => { event.preventDefault(); document.getElementById('main-content')?.focus(); }}>Pular para o conteúdo</a>
    <aside className="sidebar" aria-label="Navegação principal">
      <a className="brand" href="#overview" aria-label="GG Tracker - visão geral"><span className="brand-mark"><ChartNoAxesCombined size={25} aria-hidden="true" /></span><span className="brand-name">GG Tracker<span className="brand-caption">Controle de conversões</span></span></a>
      <span className="nav-section-label">WORKSPACE</span>
      <nav className="nav-list">{NAV.map(({ id, label, icon: Icon }) => <a key={id} href={`#${id}`} className={`nav-item${page === id ? ' active' : ''}`} aria-current={page === id ? 'page' : undefined} title={label}><Icon size={20} aria-hidden="true" /><span className="nav-label">{label}</span>{id === 'deliveries' && failedCount > 0 && <span className="nav-count" aria-label={`${failedCount} entregas com falha`}>{failedCount}</span>}</a>)}</nav>
      <div className="sidebar-footer"><div className="sidebar-footer-title"><FlaskConical size={18} />Projeto acadêmico</div><p>Uma visão clara do clique à conversão.</p><span className="workspace-badge">GG Tracker · Frontend</span></div>
    </aside>
    <div className="main-area">
      <header className="topbar"><div className="breadcrumbs">Workspace <ChevronRight size={14} aria-hidden="true" /><strong>{current.label}</strong></div><div className="profile-chip"><span>Meu workspace</span><span className="avatar" aria-label="Workspace de demonstração">GG</span></div></header>
      <main id="main-content" className="page-content" tabIndex={-1}>
        <div className="page-header"><div><p className="eyebrow">SEU PAINEL DE CONVERSÕES</p><h1>{current.label}</h1><p className="page-description">{current.description}</p></div><div className="header-actions">{(page === 'overview' || page === 'sales') && <button type="button" className="btn btn-secondary" onClick={exportSales}><ArrowDownToLine size={17} />Exportar CSV</button>}{page === 'overview' && <button className="btn btn-primary" onClick={() => navigate('destinations')}>Ver destinos <ArrowUpRight size={17} /></button>}</div></div>
        <div className="demo-banner"><div><FlaskConical size={17} aria-hidden="true" /><span><strong>Modo demonstração</strong> Dados fictícios. Alterações ficam neste navegador.</span></div><button type="button" className="btn btn-text btn-sm" onClick={() => setResetOpen(true)}><RotateCcw size={14} />Restaurar dados</button></div>
        {storageWarning && <p className="notice notice-warning storage-banner" role="status">{storageWarning}</p>}
        {page === 'overview' && <OverviewPage state={state} filters={filters} onFiltersChange={setFilters} onOpenSale={setSelectedSale} onViewSales={() => navigate('sales')} onViewDeliveries={() => navigate('deliveries')} />}
        {page === 'sales' && <SalesPage state={state} filters={filters} onFiltersChange={setFilters} onOpenSale={setSelectedSale} />}
        {page === 'deliveries' && <DeliveriesPage state={state} onRetry={onRetry} onOpenSale={setSelectedSale} />}
        {page === 'destinations' && <DestinationsPage state={state} onSave={onSave} onToggle={onToggle} />}
        <footer className="page-footer"><span>GG Tracker</span><span>Vendas e eventos, com rastreabilidade.</span></footer>
      </main>
    </div>
    <SaleDetails id={selectedSale} state={state} onClose={() => setSelectedSale(null)} onViewDeliveries={() => navigate('deliveries')} />
    <Modal open={resetOpen} title="Restaurar demonstração?" description="Os destinos editados e os reenvios simulados serão substituídos pelos dados iniciais de exemplo." onClose={() => setResetOpen(false)}><p className="notice">Esta ação afeta apenas os dados de demonstração deste navegador.</p><div className="form-actions"><button className="btn btn-secondary" onClick={() => setResetOpen(false)}>Cancelar</button><button className="btn btn-primary" onClick={() => { updateState(() => createDemoState()); setFilters(DEFAULT_FILTERS); setResetOpen(false); notify('Dados de demonstração restaurados.'); }}>Restaurar demonstração</button></div></Modal>
    {toast && <div className={`toast toast-${toast.type}`} role="status" aria-live="polite">{toast.type === 'success' && <Check size={18} aria-hidden="true" />}<span>{toast.message}</span><button className="icon-btn" onClick={() => setToast(null)} aria-label="Fechar notificação"><X size={16} /></button></div>}
  </div>;
}
