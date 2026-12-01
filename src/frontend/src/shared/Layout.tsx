import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import Sino from "@/features/notificacoes/Sino";
import Icone from "@/shared/ui/Icone";
import BotaoTema from "@/shared/ui/BotaoTema";
import { useAuth, type Perfil } from "./auth";

const MENU: Record<Perfil, { para: string; rotulo: string }[]> = {
  paciente: [
    { para: "/minhas-consultas", rotulo: "Minhas consultas" },
    { para: "/documentos", rotulo: "Meus documentos" },
    { para: "/meus-convenios", rotulo: "Meus convênios" },
    { para: "/espera/inscricoes", rotulo: "Lista de espera" },
    { para: "/espera/ofertas", rotulo: "Minhas oportunidades" },
  ],
  profissional: [
    { para: "/painel-profissional", rotulo: "Meu painel" },
    { para: "/profissional/agenda", rotulo: "Minha agenda" },
    { para: "/profissional/disponibilidade", rotulo: "Disponibilidade" },
    { para: "/profissional/avaliacoes", rotulo: "Minhas avaliações" },
    { para: "/meus-repasses", rotulo: "Meus repasses" },
  ],
  recepcao: [
    { para: "/recepcao/agendar", rotulo: "Marcar para paciente" },
    { para: "/recepcao/fila", rotulo: "Fila do dia" },
    { para: "/recepcao/salas", rotulo: "Salas" },
    { para: "/painel-chamadas", rotulo: "Painel de chamadas" },
    { para: "/caixa", rotulo: "Caixa do dia" },
    { para: "/recepcao/espera", rotulo: "Lista de espera" },
    { para: "/relatorios", rotulo: "Relatórios" },
    { para: "/auditoria", rotulo: "Auditoria" },
    { para: "/estoque", rotulo: "Estoque" },
    { para: "/integracoes", rotulo: "Integrações" },
  ],
  admin: [
    { para: "/admin/unidades", rotulo: "Unidades" },
    { para: "/admin/especialidades", rotulo: "Especialidades" },
    { para: "/admin/profissionais", rotulo: "Profissionais" },
    { para: "/admin/convenios", rotulo: "Convênios" },
    { para: "/admin/salas", rotulo: "Salas" },
    { para: "/repasses", rotulo: "Repasses" },
    { para: "/painel-chamadas", rotulo: "Painel de chamadas" },
    { para: "/admin/feriados", rotulo: "Feriados" },
    { para: "/recepcao/fila", rotulo: "Fila do dia" },
    { para: "/caixa", rotulo: "Caixa do dia" },
    { para: "/recepcao/espera", rotulo: "Lista de espera" },
    { para: "/admin/recepcao", rotulo: "Vínculos da recepção" },
    { para: "/relatorios", rotulo: "Relatórios" },
    { para: "/auditoria", rotulo: "Auditoria" },
    { para: "/estoque", rotulo: "Estoque" },
    { para: "/integracoes", rotulo: "Integrações" },
  ],
};

export default function Layout() {
  const { usuario, sair } = useAuth();
  const navegar = useNavigate();

  return (
    <>
      <a className="pular-conteudo" href="#conteudo">
        Pular para o conteúdo
      </a>
      <header className="topo">
        <Link to="/" className="marca">
          MarcaConsulta
        </Link>
        <nav aria-label="Principal">
          <Link to="/busca">Buscar profissionais</Link>
          {usuario ? (
            <>
              {MENU[usuario.perfil].map((item) => (
                <NavLink
                  key={item.para}
                  to={item.para}
                  className={({ isActive }) => (isActive ? "ativo" : undefined)}
                >
                  {item.rotulo}
                </NavLink>
              ))}
              {usuario.perfil === "paciente" && <Sino />}
              <span className="badge">{usuario.perfil}</span>
              <span className="topo-usuario">
                <Icone nome="usuario" tamanho={16} />
                <span className="suave">{usuario.nome.split(" ")[0]}</span>
              </span>
              <BotaoTema />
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
          ) : (
            <>
              <Link to="/login">Entrar</Link>
              <Link to="/cadastro" className="botao">
                Criar conta
              </Link>
            </>
          )}
        </nav>
      </header>
      <main className="conteudo" id="conteudo">
        <Outlet />
      </main>
    </>
  );
}
