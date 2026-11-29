import { useEffect, useRef, useState } from "react";
import { Link, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "@/shared/auth";
import Icone from "@/shared/ui/Icone";
import BotaoTema from "@/shared/ui/BotaoTema";

const LINKS = [
  { rotulo: "Início", href: "#inicio" },
  { rotulo: "Especialidades", href: "#especialidades" },
  { rotulo: "Profissionais", href: "#profissionais" },
  { rotulo: "Como funciona", href: "#como-funciona" },
];

/** Layout público da Landing: header sticky com menu mobile acessível e rodapé
 * institucional (sem dados de contato fictícios). */
export default function PublicoLayout() {
  const { usuario, carregando, sair } = useAuth();
  const [aberto, setAberto] = useState(false);
  const navegar = useNavigate();
  const botaoRef = useRef<HTMLButtonElement>(null);
  const primeiroLinkRef = useRef<HTMLAnchorElement>(null);

  function acesso() {
    // Enquanto a sessão persistida está sendo verificada, não expõe botões de
    // visitante para evitar piscar a interface antes de saber se há sessão.
    if (carregando) return null;
    if (usuario) {
      return (
        <>
          <span className="suave">{usuario.nome.split(" ")[0]}</span>
          <button
            className="secundario"
            onClick={async () => {
              await sair();
              navegar("/");
            }}
          >
            Sair
          </button>
        </>
      );
    }
    return (
      <>
        <Link to="/login">Entrar</Link>
        <Link to="/cadastro" className="botao">
          Criar conta
        </Link>
      </>
    );
  }

  useEffect(() => {
    if (!aberto) return;
    primeiroLinkRef.current?.focus();
    function aoTeclar(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setAberto(false);
        botaoRef.current?.focus();
      }
    }
    document.addEventListener("keydown", aoTeclar);
    return () => document.removeEventListener("keydown", aoTeclar);
  }, [aberto]);

  return (
    <>
      <a className="pular-conteudo" href="#conteudo">
        Pular para o conteúdo
      </a>
      <header className="topo-publico">
        <div className="topo-publico-interno">
          <Link to="/" className="marca">
            MarcaConsulta
          </Link>
          <nav className="nav-publico" aria-label="Principal">
            {LINKS.map((l) => (
              <a key={l.rotulo} href={l.href}>
                {l.rotulo}
              </a>
            ))}
          </nav>
          <div className="nav-publico-acoes">
            {acesso()}
            <BotaoTema />
          </div>
          <div className="menu-mobile">
            <button
              ref={botaoRef}
              className="secundario"
              aria-expanded={aberto}
              aria-controls="menu-publico"
              aria-label={aberto ? "Fechar menu" : "Abrir menu"}
              onClick={() => setAberto((v) => !v)}
            >
              <Icone nome={aberto ? "fechar" : "menu"} />
            </button>
            {aberto && (
              <nav id="menu-publico" className="menu-painel" aria-label="Menu móvel" onClick={() => setAberto(false)}>
                <a href="#inicio" ref={primeiroLinkRef}>
                  Início
                </a>
                {LINKS.slice(1).map((l) => (
                  <a key={l.rotulo} href={l.href}>
                    {l.rotulo}
                  </a>
                ))}
                {acesso()}
                <BotaoTema />
              </nav>
            )}
          </div>
        </div>
      </header>
      <main id="conteudo">
        <Outlet />
      </main>
      <footer className="rodape-publico">
        <div className="rodape-publico-interno">
          <div className="rodape-grid">
            <span className="marca">MarcaConsulta</span>
            <nav aria-label="Rodapé">
              {LINKS.map((l) => (
                <a key={l.rotulo} href={l.href}>
                  {l.rotulo}
                </a>
              ))}
            </nav>
            <div className="rodape-acesso">{acesso()}</div>
          </div>
          <p className="rodape-nota">
            Privacidade: seus dados são tratados conforme a LGPD e usados apenas para o agendamento e o
            atendimento.
          </p>
        </div>
      </footer>
    </>
  );
}
