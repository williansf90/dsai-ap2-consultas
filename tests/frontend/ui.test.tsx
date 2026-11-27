import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { vi } from "vitest";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Icone, { NOMES_ICONES } from "@/shared/ui/Icone";
import Modal from "@/shared/ui/Modal";
import Paginacao from "@/shared/ui/Paginacao";
import Spinner from "@/shared/ui/Spinner";

// ---------- ícones ----------

describe("Icone", () => {
  test("sem rótulo fica oculto para leitores de tela", () => {
    const { container } = render(<Icone nome="busca" />);
    const svg = container.querySelector("svg");
    expect(svg).toBeInTheDocument();
    expect(svg).toHaveAttribute("aria-hidden", "true");
    expect(svg).not.toHaveAttribute("role");
  });

  test("com rótulo vira imagem acessível", () => {
    const { container } = render(<Icone nome="sino" rotulo="Notificações" />);
    const svg = container.querySelector("svg");
    expect(svg).toHaveAttribute("role", "img");
    expect(svg).toHaveAttribute("aria-label", "Notificações");
    expect(svg).not.toHaveAttribute("aria-hidden");
  });

  test("todos os ícones do catálogo renderizam", () => {
    for (const nome of NOMES_ICONES) {
      const { container, unmount } = render(<Icone nome={nome} />);
      expect(container.querySelector("svg")).toBeInTheDocument();
      unmount();
    }
  });
});

// ---------- modal ----------

function CenarioModal({ abertoInicial = true }: { abertoInicial?: boolean }) {
  const [aberto, setAberto] = useState(abertoInicial);
  return (
    <div>
      <button onClick={() => setAberto(true)}>Abrir</button>
      <Modal
        aberto={aberto}
        titulo="Confirmar ação"
        aoFechar={() => setAberto(false)}
        acoes={
          <>
            <button onClick={() => setAberto(false)}>Voltar</button>
            <button onClick={() => setAberto(false)}>Confirmar</button>
          </>
        }
      >
        <p>Texto do diálogo.</p>
      </Modal>
    </div>
  );
}

describe("Modal", () => {
  test("aberto vira dialog com aria-modal e recebe o foco inicial", () => {
    render(<CenarioModal />);
    const dialogo = screen.getByRole("dialog", { name: "Confirmar ação" });
    expect(dialogo).toHaveAttribute("aria-modal", "true");
    expect(dialogo).toHaveFocus();
  });

  test("Escape chama aoFechar", async () => {
    const aoFechar = vi.fn();
    render(
      <Modal aberto titulo="T" aoFechar={aoFechar}>
        <p>Texto.</p>
      </Modal>,
    );
    await userEvent.keyboard("{Escape}");
    expect(aoFechar).toHaveBeenCalledTimes(1);
  });

  test("clique no backdrop fecha; clique dentro não", () => {
    const aoFechar = vi.fn();
    const { container } = render(
      <Modal aberto titulo="T" aoFechar={aoFechar}>
        <p>Conteúdo</p>
      </Modal>,
    );
    fireEvent.click(screen.getByText("Conteúdo"));
    expect(aoFechar).not.toHaveBeenCalled();
    fireEvent.click(container.querySelector(".modal-fundo")!);
    expect(aoFechar).toHaveBeenCalledTimes(1);
  });

  test("Tab fica aprisionado entre o primeiro e o último foco", async () => {
    render(<CenarioModal />);
    const voltar = screen.getByRole("button", { name: "Voltar" });
    const confirmar = screen.getByRole("button", { name: "Confirmar" });
    confirmar.focus();
    await userEvent.tab();
    expect(voltar).toHaveFocus();
    await userEvent.tab({ shift: true });
    expect(confirmar).toHaveFocus();
  });

  test("ao fechar, devolve o foco ao disparador", async () => {
    render(<CenarioModal abertoInicial={false} />);
    const abrir = screen.getByRole("button", { name: "Abrir" });
    await userEvent.click(abrir);
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Confirmar" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(abrir).toHaveFocus();
  });
});

// ---------- paginação ----------

describe("Paginacao", () => {
  test("não renderiza quando há uma única página", () => {
    const { container } = render(<Paginacao pagina={1} paginas={1} aoMudar={() => {}} />);
    expect(container).toBeEmptyDOMElement();
  });

  test("mostra o resumo padrão e chama aoMudar ao avançar e voltar", async () => {
    const aoMudar = vi.fn();
    render(<Paginacao pagina={2} paginas={3} aoMudar={aoMudar} />);
    expect(screen.getByText("Página 2 de 3")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Anterior" }));
    expect(aoMudar).toHaveBeenLastCalledWith(1);
    await userEvent.click(screen.getByRole("button", { name: "Próxima" }));
    expect(aoMudar).toHaveBeenLastCalledWith(3);
  });

  test("desabilita nas bordas e aceita resumo customizado", () => {
    render(
      <Paginacao pagina={1} paginas={2} aoMudar={() => {}} resumo="Página 1 de 2 · 25 registro(s)" />,
    );
    expect(screen.getByRole("button", { name: "Anterior" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Próxima" })).toBeEnabled();
    expect(screen.getByText("Página 1 de 2 · 25 registro(s)")).toBeInTheDocument();
  });
});

// ---------- loading e vazio ----------

describe("Spinner", () => {
  test("anuncia carregamento com role status e rótulo visível", () => {
    render(<Spinner rotulo="Buscando…" />);
    expect(screen.getByRole("status")).toHaveTextContent("Buscando…");
  });
});

describe("EstadoVazio", () => {
  test("mostra título, descrição e ação", () => {
    render(
      <EstadoVazio titulo="Nada por aqui." descricao="Tente novamente." acao={<button>Voltar</button>} />,
    );
    expect(screen.getByText("Nada por aqui.")).toBeInTheDocument();
    expect(screen.getByText("Tente novamente.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Voltar" })).toBeInTheDocument();
  });
});
