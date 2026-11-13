// @vitest-environment jsdom

import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import App from './App';
import { createDemoState } from './data/demo';
import type { TrackerState } from './domain/types';
import { STORAGE_KEY } from './services/trackerStore';

beforeAll(() => {
  // A simulated DOM has no real browser top layer or native modal focus trap.
  // These shims only expose the open/closed state requested by React.
  Object.defineProperty(HTMLDialogElement.prototype, 'showModal', {
    configurable: true,
    value(this: HTMLDialogElement) { this.setAttribute('open', ''); },
  });
  Object.defineProperty(HTMLDialogElement.prototype, 'close', {
    configurable: true,
    value(this: HTMLDialogElement) { this.removeAttribute('open'); },
  });
});

beforeEach(() => {
  window.localStorage.clear();
  window.history.replaceState(null, '', '/');
  vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined);
});

afterEach(() => {
  cleanup();
  window.localStorage.clear();
  window.history.replaceState(null, '', '/');
  vi.restoreAllMocks();
});

async function navigate(label: string) {
  fireEvent.click(screen.getByRole('link', { name: new RegExp(`^${label}`) }));
  await screen.findByRole('heading', { name: label, level: 1 });
}

function persisted(): TrackerState {
  return JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? 'null') as TrackerState;
}

describe('frontend workflows in a simulated DOM', () => {
  it('navigates, combines sales filters and opens the selected sale with its event evidence', async () => {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(createDemoState()));
    render(<App />);
    expect(screen.getByRole('heading', { name: 'Visão geral', level: 1 })).toBeTruthy();
    await navigate('Vendas');

    fireEvent.change(screen.getByLabelText('Período', { selector: 'select' }), { target: { value: 'tudo' } });
    fireEvent.change(screen.getByLabelText('Origem', { selector: 'select' }), { target: { value: 'meta' } });
    fireEvent.change(screen.getByLabelText('Status', { selector: 'select' }), { target: { value: 'aprovada' } });
    fireEvent.change(screen.getByRole('searchbox', { name: 'Buscar vendas' }), { target: { value: 'VEN-1048' } });
    expect(screen.getAllByRole('row')).toHaveLength(2);
    expect(screen.getByRole('button', { name: 'VEN-1048' })).toBeTruthy();

    fireEvent.change(screen.getByLabelText('Origem', { selector: 'select' }), { target: { value: 'google' } });
    expect(screen.getByText('Nenhuma venda encontrada')).toBeTruthy();
    fireEvent.change(screen.getByLabelText('Origem', { selector: 'select' }), { target: { value: 'meta' } });
    fireEvent.click(screen.getByRole('button', { name: 'Abrir detalhes da venda VEN-1048' }));

    const dialog = await screen.findByRole('dialog', { name: 'Venda VEN-1048' });
    expect(within(dialog).getByText('evt_demo_1048')).toBeTruthy();
    expect(within(dialog).getByText('demo_fbclid_1048')).toBeTruthy();
    expect(within(dialog).getByText('3 entregas')).toBeTruthy();
    fireEvent.click(within(dialog).getByRole('button', { name: 'Fechar' }));
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Venda VEN-1048' })).toBeNull());
    expect(screen.getByRole('link', { name: 'Vendas' }).getAttribute('aria-current')).toBe('page');
  });

  it('validates destination inputs, rejects a duplicate and restores a saved destination after remounting', async () => {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(createDemoState()));
    const mounted = render(<App />);
    await navigate('Destinos');
    fireEvent.click(screen.getByRole('button', { name: 'Novo destino' }));
    const dialog = await screen.findByRole('dialog', { name: 'Novo destino de conversão' });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Cadastrar destino' }));
    expect(within(dialog).getByText('Use um nome entre 2 e 80 caracteres.')).toBeTruthy();
    expect(within(dialog).getByLabelText('Nome do destino').getAttribute('aria-invalid')).toBe('true');

    fireEvent.change(within(dialog).getByLabelText('Nome do destino'), { target: { value: '  Conversões de teste  ' } });
    fireEvent.change(within(dialog).getByLabelText('Plataforma', { selector: 'select' }), { target: { value: 'google' } });
    fireEvent.change(within(dialog).getByLabelText('Identificador externo'), { target: { value: 'demo-google-001' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Cadastrar destino' }));
    expect(within(dialog).getByText('Esse identificador já está cadastrado nesta plataforma.')).toBeTruthy();
    expect(persisted().destinos).toHaveLength(3);

    fireEvent.change(within(dialog).getByLabelText('Identificador externo'), { target: { value: 'demo-google-novo' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Cadastrar destino' }));
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Novo destino de conversão' })).toBeNull());
    expect(screen.getByText('Conversões de teste')).toBeTruthy();
    expect(persisted().destinos).toHaveLength(4);
    expect(persisted().destinos.at(-1)).toMatchObject({ nome: 'Conversões de teste', identificadorExterno: 'demo-google-novo', plataforma: 'google', ativo: true });

    mounted.unmount();
    render(<App />);
    await screen.findByRole('heading', { name: 'Destinos', level: 1 });
    expect(screen.getByText('Conversões de teste')).toBeTruthy();
    expect(screen.getByText('4 de 4 destinos')).toBeTruthy();
  });

  it('simulates a failed delivery retry, updates its visible state and preserves the same event in storage', async () => {
    const initial = createDemoState();
    const failed = initial.entregas.find(delivery => delivery.status === 'falha' && delivery.destinoId === 'dest_demo_meta')!;
    const destination = initial.destinos.find(entry => entry.id === failed.destinoId)!;
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(initial));
    render(<App />);
    await navigate('Entregas de eventos');
    fireEvent.change(screen.getByLabelText('Plataforma das entregas'), { target: { value: 'meta' } });
    fireEvent.change(screen.getByLabelText('Status das entregas'), { target: { value: 'falha' } });
    fireEvent.change(screen.getByRole('searchbox', { name: 'Buscar entrega' }), { target: { value: failed.eventId } });
    expect(screen.getAllByRole('row')).toHaveLength(2);

    const button = screen.getByRole('button', { name: `Simular reenvio do evento ${failed.eventId} para ${destination.nome}` });
    fireEvent.click(button);
    expect((button as HTMLButtonElement).disabled).toBe(true);
    expect(button.textContent).toContain('Simulando...');
    await waitFor(() => expect(persisted().entregas.find(delivery => delivery.id === failed.id)?.status).toBe('enviada'), { timeout: 2000 });

    const saved = persisted();
    expect(saved.entregas).toHaveLength(initial.entregas.length);
    expect(saved.entregas.find(delivery => delivery.id === failed.id)).toMatchObject({
      id: failed.id, eventId: failed.eventId, destinoId: failed.destinoId,
      status: 'enviada', tentativas: failed.tentativas + 1, ultimoErro: null,
    });
    expect(screen.getByText('Reenvio simulado concluído. Nenhum evento real foi enviado.')).toBeTruthy();
    expect(screen.getByText('Nenhuma entrega encontrada')).toBeTruthy();
    fireEvent.change(screen.getByLabelText('Status das entregas'), { target: { value: 'enviada' } });
    const row = screen.getAllByRole('row')[1];
    expect(within(row).getByText('Enviada')).toBeTruthy();
    expect(within(row).getByText(String(failed.tentativas + 1))).toBeTruthy();
    expect(within(row).queryByRole('button', { name: /Simular reenvio/ })).toBeNull();
  });
});
