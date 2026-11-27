import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { Estrelas } from "@/features/avaliacoes/Estrelas";
import FormularioBusca from "@/features/busca/FormularioBusca";
import type { Filtros, PaginaBusca } from "@/features/busca/tipos";
import { api } from "@/shared/api";
import AvatarProfissional from "@/shared/AvatarProfissional";
import { iconeDeEspecialidade } from "@/shared/especialidades";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Icone from "@/shared/ui/Icone";
import Spinner from "@/shared/ui/Spinner";

const PASSOS = [
  { titulo: "Encontre um profissional", texto: "Busque por especialidade, unidade ou nome e conheça os profissionais da clínica." },
  { titulo: "Escolha um horário", texto: "Veja os horários livres em tempo real e escolha o que cabe na sua rotina." },
  { titulo: "Crie sua conta ou entre", texto: "Para agendar, basta ter uma conta de paciente. Leva menos de um minuto." },
  { titulo: "Confirme sua consulta", texto: "Revise os dados e confirme. Pronto: sua consulta está marcada." },
];

function ErroComTentativa({ erro, aoTentar }: { erro: unknown; aoTentar: () => void }) {
  return (
    <div className="alerta alerta-erro secao-alerta" role="alert">
      <p>{(erro as Error).message}</p>
      <button className="botao-terciario" onClick={aoTentar}>
        Tentar novamente
      </button>
    </div>
  );
}

function NotaResumo({ nota, total }: { nota: number | null; total: number }) {
  if (nota === null) {
    return <span className="suave">Ainda sem avaliações</span>;
  }
  return (
    <span className="cartao-profissional-nota">
      <Estrelas nota={nota} />
      <strong>Nota {nota.toFixed(1)}</strong>
      <span className="suave">
        ({total} {total === 1 ? "avaliação" : "avaliações"})
      </span>
    </span>
  );
}

function SecaoEspecialidades() {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["filtros"],
    queryFn: () => api<Filtros>("/publico/filtros"),
  });
  return (
    <section id="especialidades" className="secao">
      <div className="secao-interna">
        <h2 className="secao-titulo">Especialidades</h2>
        <p className="secao-subtitulo">Conheça as áreas de atendimento disponíveis na clínica.</p>
        {isLoading && <Spinner rotulo="Carregando especialidades…" />}
        {error && <ErroComTentativa erro={error} aoTentar={() => refetch()} />}
        {data && data.especialidades.length === 0 && <EstadoVazio titulo="Nenhuma especialidade cadastrada ainda." />}
        {data && data.especialidades.length > 0 && (
          <ul className="especialidades-grade">
            {data.especialidades.map((e) => (
              <li key={e.id}>
                <Link to={`/busca?especialidade_id=${e.id}`} className="cartao-especialidade">
                  <span className="cartao-especialidade-icone">
                    <Icone nome={iconeDeEspecialidade(e.nome)} tamanho={28} />
                  </span>
                  <span>{e.nome}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}

function SecaoProfissionais() {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["landing-profissionais"],
    queryFn: () => api<PaginaBusca>("/publico/profissionais?ordem=proximo"),
  });
  return (
    <section id="profissionais" className="secao secao-alt">
      <div className="secao-interna">
        <h2 className="secao-titulo">Profissionais</h2>
        <p className="secao-subtitulo">Quem atende, onde atende e como foi avaliado por outros pacientes.</p>
        {isLoading && <Spinner rotulo="Carregando profissionais…" />}
        {error && <ErroComTentativa erro={error} aoTentar={() => refetch()} />}
        {data && data.itens.length === 0 && (
          <EstadoVazio
            titulo="Nenhum profissional encontrado no momento."
            descricao="Tente novamente mais tarde ou use a busca."
            acao={
              <Link to="/busca" className="botao-secundario">
                Ir para a busca
              </Link>
            }
          />
        )}
        {data && data.itens.length > 0 && (
          <>
            <ul className="cartoes-profissionais">
              {data.itens.map((p) => (
                <li key={p.id}>
                  <article className="cartao cartao-profissional">
                    <div className="cartao-profissional-topo">
                      <AvatarProfissional nome={p.nome} fotoUrl={p.foto_url} tamanho={64} />
                      <div>
                        <h3>{p.nome}</h3>
                        <p className="suave">{p.especialidades.join(", ")}</p>
                      </div>
                    </div>
                    <NotaResumo nota={p.nota_media} total={p.total_avaliacoes} />
                    <p className="suave">{p.unidades.join(" · ")}</p>
                    <Link to={`/profissionais/${p.id}`} className="botao-secundario">
                      Ver perfil
                    </Link>
                  </article>
                </li>
              ))}
            </ul>
            <p className="secao-mais">
              <Link to="/busca" className="botao-terciario">
                Ver todos os profissionais
              </Link>
            </p>
          </>
        )}
      </div>
    </section>
  );
}

/** Landing Page pública (rota `/`). Busca, especialidades e profissionais reais
 * (Fase 3); a seção de horários livres entra na Fase 4 — sem dados fictícios. */
export default function Landing() {
  const navegar = useNavigate();
  return (
    <div className="landing">
      <section id="inicio" className="hero">
        <div className="secao-interna">
          <h1>Sua saúde merece cuidado e praticidade.</h1>
          <p className="hero-subtitulo">
            Encontre profissionais, consulte horários disponíveis e agende sua próxima consulta.
          </p>
          <div className="hero-busca">
            <FormularioBusca inicial={new URLSearchParams()} aoBuscar={(params) => navegar(`/busca?${params}`)} />
          </div>
        </div>
      </section>

      <SecaoEspecialidades />
      <SecaoProfissionais />

      <section id="horarios" className="secao">
        <div className="secao-interna">
          <h2 className="secao-titulo">Horários disponíveis</h2>
          <p className="secao-subtitulo">Consulte os horários livres sem precisar de cadastro.</p>
          <div className="placeholder-area">
            <p>A consulta de horários livres chega na próxima etapa.</p>
          </div>
        </div>
      </section>

      <section id="como-funciona" className="secao secao-alt">
        <div className="secao-interna">
          <h2 className="secao-titulo">Como funciona</h2>
          <p className="secao-subtitulo">Quatro passos simples entre você e o seu atendimento.</p>
          <div className="passos">
            {PASSOS.map((p, i) => (
              <article key={p.titulo} className="passo-item">
                <span className="passo-numero" aria-hidden="true">
                  {i + 1}
                </span>
                <h3>{p.titulo}</h3>
                <p className="suave">{p.texto}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section id="espera" className="secao">
        <div className="secao-interna">
          <h2 className="secao-titulo">Lista de espera</h2>
          <p className="secao-subtitulo">Não achou um horário? A lista de espera avisa você quando surgir uma vaga compatível.</p>
          <div className="espera-chamada">
            <p>
              Você escolhe os critérios, e a clínica oferece a vaga. O aceite é sempre seu — nada é marcado
              automaticamente.
            </p>
            <Link to="/cadastro" className="botao">
              Criar conta
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
