import { act, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { vi } from "vitest";
import SeletorHorarios, { type HorarioLivre } from "@/features/agenda/SeletorHorarios";
import { mockFetch, renderizar } from "./apoio";

// Data fixa: 2026-11-15T12:00:00Z = domingo, 15/11/2026 em America/Sao_Paulo.
// A janela consultável fica 2026-11-15 → 2026-12-15 (hoje → hoje+30).
const DataReal = Date;

function usarDataFixa() {
  class DataFixa extends DataReal {
    constructor(...args: unknown[]) {
      if (args.length === 0) {
        super("2026-11-15T12:00:00Z");
        return;
      }
      super(args[0] as string);
    }
    static now(): number {
      return new DataReal("2026-11-15T12:00:00Z").getTime();
    }
  }
  vi.stubGlobal("Date", DataFixa);
}

afterEach(() => {
  vi.unstubAllGlobals();
});

const HOJE = "2026-11-15";
const AMANHA = "2026-11-16"; // segunda
const DIA2 = "2026-11-17"; // terça
const DIA5 = "2026-11-20"; // sexta
const DIA9 = "2026-11-24"; // terça da semana seguinte
const ONTEM = "2026-11-14"; // sábado (passado)
const FORA = "2026-12-16"; // além de hoje+30

const slot = (dia: string, hora: string, unidadeId = 5): HorarioLivre => ({
  inicio: `${dia}T${hora}:00-03:00`,
  fim: `${dia}T${hora}:30-03:00`,
  unidade_id: unidadeId,
});

const DUAS_UNIDADES = [
  { id: 5, nome: "Unidade Centro" },
  { id: 7, nome: "Unidade Norte" },
];

function Painel({ aoSelecionar }: { aoSelecionar?: (h: HorarioLivre) => void }) {
  const [selecionado, setSelecionado] = useState<HorarioLivre | null>(null);
  return (
    <SeletorHorarios
      profissionalId={10}
      tipoConsultaId={3}
      unidades={DUAS_UNIDADES}
      selecionado={selecionado}
      aoSelecionar={(h) => {
        setSelecionado(h);
        aoSelecionar?.(h);
      }}
    />
  );
}

function PainelComUnidade() {
  const [unidadeId, setUnidadeId] = useState<number | null>(null);
  const [selecionado, setSelecionado] = useState<HorarioLivre | null>(null);
  return (
    <>
      <button onClick={() => setUnidadeId(unidadeId === 5 ? 7 : unidadeId === 7 ? null : 5)}>
        Alternar unidade
      </button>
      <SeletorHorarios
        profissionalId={10}
        tipoConsultaId={3}
        unidades={DUAS_UNIDADES}
        selecionado={selecionado}
        aoSelecionar={setSelecionado}
        unidadeId={unidadeId}
      />
    </>
  );
}

function renderSeletor(horarios: unknown[], aoSelecionar?: (h: HorarioLivre) => void) {
  const fetch = mockFetch((url) => (url.includes("/horarios-livres") ? { corpo: horarios } : undefined));
  renderizar(<Painel aoSelecionar={aoSelecionar} />);
  return fetch;
}

test("faixa mostra dia da semana, número e contagem; só o dia selecionado tem horários", async () => {
  usarDataFixa();
  // ordem invertida de propósito: o primeiro dia com horários continua sendo 16/11 (ordenado por data)
  renderSeletor([slot(DIA2, "10:00"), slot(AMANHA, "09:00"), slot(AMANHA, "08:00")]);

  const regiao = await screen.findByRole("region", { name: /16\/11/ });
  expect(within(regiao).getByRole("button", { name: /08:00/ })).toBeInTheDocument();
  expect(within(regiao).getByRole("button", { name: /09:00/ })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /10:00/ })).not.toBeInTheDocument(); // outro dia, oculto

  const dia16 = screen.getByRole("button", { name: /16\/11, 2 horários/ });
  expect(dia16).toHaveAttribute("aria-pressed", "true");
  expect(within(dia16).getByText("seg")).toBeInTheDocument();
  expect(within(dia16).getByText("16")).toBeInTheDocument();
  expect(within(dia16).getByText("2")).toBeInTheDocument(); // contagem
  expect(screen.getByRole("button", { name: /17\/11, 1 horário/ })).toHaveAttribute("aria-pressed", "false");
  expect(screen.getByRole("button", { name: /18\/11, sem horários/ })).toBeDisabled();
});

test("trocar de dia é instantâneo, sem nova requisição e sem recarregar a página", async () => {
  usarDataFixa();
  const fetch = renderSeletor([slot(AMANHA, "08:00"), slot(DIA2, "10:00")]);

  await screen.findByRole("button", { name: /08:00/ });
  await userEvent.click(screen.getByRole("button", { name: /17\/11/ }));
  expect(screen.getByRole("button", { name: /10:00/ })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /08:00/ })).not.toBeInTheDocument();
  // sem recarregar a página: nenhuma requisição nova de disponibilidade e nenhum POST
  expect(fetch.mock.calls.filter(([u]) => String(u).includes("/horarios-livres"))).toHaveLength(1);
  expect(fetch.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
});

test("setas navegam entre as semanas com horários e desabilitam nos extremos", async () => {
  usarDataFixa();
  renderSeletor([slot(AMANHA, "08:00"), slot(DIA9, "09:00")]);

  await screen.findByRole("button", { name: /08:00/ });
  expect(screen.getByRole("button", { name: "Semana anterior" })).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "Próxima semana" }));
  expect(screen.getByRole("button", { name: /09:00/ })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /24\/11/ })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByRole("button", { name: "Próxima semana" })).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "Semana anterior" }));
  expect(screen.getByRole("button", { name: /08:00/ })).toBeInTheDocument();

});

test("uma única semana com horários desabilita as duas setas", async () => {
  usarDataFixa();
  renderSeletor([slot(AMANHA, "08:00")]);
  await screen.findByRole("button", { name: /08:00/ });
  expect(screen.getByRole("button", { name: "Semana anterior" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Próxima semana" })).toBeDisabled();
});

test("calendário desabilita dias sem horários, passados e fora do período e seleciona outra data", async () => {
  usarDataFixa();
  renderSeletor([slot(AMANHA, "08:00"), slot(AMANHA, "09:00"), slot(DIA5, "13:00"), slot(ONTEM, "10:00"), slot(FORA, "10:00")]);

  await screen.findByRole("button", { name: /08:00/ });
  await userEvent.click(screen.getByRole("button", { name: "Escolher outra data" }));
  const dialogo = await screen.findByRole("dialog", { name: "Escolher outra data" });
  expect(screen.getByText("novembro de 2026")).toBeInTheDocument();
  expect(within(dialogo).getByRole("button", { name: "Mês anterior" })).toBeDisabled();

  const dia16 = within(dialogo).getByRole("button", { name: /16\/11, 2 horários/ });
  expect(dia16).not.toBeDisabled();
  expect(dia16).toHaveAttribute("aria-current", "date");
  expect(within(dialogo).getByRole("button", { name: /15\/11, sem horários/ })).toBeDisabled();
  expect(within(dialogo).getByRole("button", { name: /14\/11, fora do período consultável/ })).toBeDisabled();
  expect(within(dialogo).getByRole("button", { name: /20\/11, 1 horário/ })).not.toBeDisabled();

  // dezembro: limites do mês e dias além da janela consultável
  await userEvent.click(within(dialogo).getByRole("button", { name: "Próximo mês" }));
  expect(screen.getByText("dezembro de 2026")).toBeInTheDocument();
  expect(within(dialogo).getByRole("button", { name: "Próximo mês" })).toBeDisabled();
  expect(within(dialogo).getByRole("button", { name: /16\/12, fora do período consultável/ })).toBeDisabled();
  await userEvent.click(within(dialogo).getByRole("button", { name: "Mês anterior" }));
  expect(screen.getByText("novembro de 2026")).toBeInTheDocument();

  // escolher um dia disponível fecha o modal e mostra os horários do dia
  await userEvent.click(within(dialogo).getByRole("button", { name: /20\/11/ }));
  expect(screen.queryByRole("dialog", { name: "Escolher outra data" })).not.toBeInTheDocument();
  const regiao = screen.getByRole("region", { name: /20\/11/ });
  expect(within(regiao).getByRole("button", { name: /13:00/ })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /08:00/ })).not.toBeInTheDocument();
});

test("selecionar horário marca aria-pressed, preserva o ISO completo e não faz POST", async () => {
  usarDataFixa();
  const aoSelecionar = vi.fn();
  const isoComOffset = { inicio: "2026-11-16T08:00:00+01:00", fim: "2026-11-16T08:30:00+01:00", unidade_id: 5 };
  const fetch = renderSeletor([isoComOffset], aoSelecionar);

  const chip = await screen.findByRole("button", { name: /04:00/ }); // 08:00+01:00 = 04:00 em SP
  await userEvent.click(chip);
  expect(chip).toHaveAttribute("aria-pressed", "true");
  expect(aoSelecionar).toHaveBeenCalledWith(isoComOffset);
  expect(fetch.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
});

test("erro mostra tentar novamente (que refaz a consulta) e vazio mostra o aviso dos 30 dias", async () => {
  usarDataFixa();
  let chamadas = 0;
  mockFetch((url) => {
    if (!url.includes("/horarios-livres")) return undefined;
    chamadas += 1;
    return chamadas === 1
      ? { status: 500, corpo: { detail: "Erro no servidor. Tente novamente em instantes." } }
      : { corpo: [slot(AMANHA, "08:00")] };
  });
  renderizar(<Painel />);
  const alerta = await screen.findByRole("alert");
  expect(alerta).toHaveTextContent("Erro no servidor");
  await userEvent.click(within(alerta).getByRole("button", { name: "Tentar novamente" }));
  expect(await screen.findByRole("button", { name: /08:00/ })).toBeInTheDocument();

  renderSeletor([]);
  expect(
    await screen.findByText("Sem horários livres para os filtros escolhidos nos próximos 30 dias."),
  ).toBeInTheDocument();
});

test("carregamento mostra o indicador antes de os horários chegarem", async () => {
  usarDataFixa();
  let resolver!: (r: Response) => void;
  vi.stubGlobal(
    "fetch",
    vi.fn(() => new Promise<Response>((res) => (resolver = res))),
  );
  renderizar(<Painel />);
  expect(screen.getByText("Carregando horários…")).toBeInTheDocument();
  act(() => resolver(new Response(JSON.stringify([slot(AMANHA, "08:00")]), { status: 200 })));
  expect(await screen.findByRole("button", { name: /08:00/ })).toBeInTheDocument();
});

test("unidadeId filtra contagens e horários da faixa", async () => {
  usarDataFixa();
  mockFetch((url) =>
    url.includes("/horarios-livres")
      ? { corpo: [slot(AMANHA, "08:00", 5), slot(AMANHA, "09:00", 7), slot(DIA2, "10:00", 5)] }
      : undefined,
  );
  renderizar(<PainelComUnidade />);

  await screen.findByRole("button", { name: /08:00/ });
  // sem filtro: 16/11 com 2 horários (08:00 e 09:00)
  expect(screen.getByRole("button", { name: /16\/11, 2 horários/ })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /09:00/ })).toBeInTheDocument();

  await userEvent.click(screen.getByRole("button", { name: "Alternar unidade" })); // unidade 5
  expect(screen.getByRole("button", { name: /16\/11, 1 horário/ })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /08:00/ })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /09:00/ })).not.toBeInTheDocument();

  await userEvent.click(screen.getByRole("button", { name: "Alternar unidade" })); // unidade 7
  expect(screen.getByRole("button", { name: /16\/11, 1 horário/ })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /08:00/ })).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: /09:00/ })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /17\/11, sem horários/ })).toBeDisabled();
});
