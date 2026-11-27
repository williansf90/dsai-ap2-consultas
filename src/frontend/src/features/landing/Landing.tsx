import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import SeletorHorarios, { type HorarioLivre } from "@/features/agenda/SeletorHorarios";
import { Estrelas } from "@/features/avaliacoes/Estrelas";
import FormularioBusca from "@/features/busca/FormularioBusca";
import type { Filtros, PaginaBusca } from "@/features/busca/tipos";
import type { ProfissionalPublico } from "@/features/clinicas/PaginaProfissional";
import { api } from "@/shared/api";
import AvatarProfissional from "@/shared/AvatarProfissional";
import { formatarDataHora, formatarPreco } from "@/shared/datas";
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

function SecaoHorarios() {
  const navegar = useNavigate();
  const [profissionalId, setProfissionalId] = useState<number | null>(null);
  const [tipoId, setTipoId] = useState<number | null>(null);
  const [unidadeId, setUnidadeId] = useState<number | null>(null);
  const [horario, setHorario] = useState<HorarioLivre | null>(null);

  const profissionais = useQuery({
    queryKey: ["landing-horarios-profissionais"],
    queryFn: async () => {
      const primeira = await api<PaginaBusca>("/publico/profissionais?ordem=proximo&pagina=1");
      if (primeira.paginas <= 1) return primeira.itens;
      const restantes = await Promise.all(
        Array.from({ length: primeira.paginas - 1 }, (_, i) =>
          api<PaginaBusca>(`/publico/profissionais?ordem=proximo&pagina=${i + 2}`),
        ),
      );
      return [...primeira.itens, ...restantes.flatMap((p) => p.itens)];
    },
  });

  const prof = useQuery({
    queryKey: ["profissional", String(profissionalId)],
    queryFn: () => api<ProfissionalPublico>(`/publico/profissionais/${profissionalId}`),
    enabled: Boolean(profissionalId),
  });

  const tipos = prof.data?.especialidades.flatMap((e) => e.tipos.map((t) => ({ ...t, especialidade: e.nome }))) ?? [];
  const tipoAtivo = tipoId && tipos.some((t) => t.id === tipoId) ? tipoId : (tipos[0]?.id ?? null);
  const unidades = prof.data?.unidades ?? [];
  const unidadeAtiva = unidadeId && unidades.some((u) => u.id === unidadeId) ? unidadeId : (unidades[0]?.id ?? null);
  const nomeUnidade = (id: number) => unidades.find((u) => u.id === id)?.nome ?? "";

  function agendar() {
    if (!prof.data || !tipoAtivo || !horario) return;
    const params = new URLSearchParams();
    params.set("profissional", String(prof.data.id));
    params.set("tipo", String(tipoAtivo));
    params.set("unidade", String(horario.unidade_id));
    params.set("inicio", horario.inicio);
    navegar(`/agendar/confirmar?${params.toString()}`);
  }

  return (
    <section id="horarios" className="secao secao-alt">
      <div className="secao-interna">
        <h2 className="secao-titulo">Horários disponíveis</h2>
        <p className="secao-subtitulo">Escolha um profissional e veja os horários livres, sem precisar de cadastro.</p>
        <div className="horarios-painel">
          <form className="horarios-filtros cartao" onSubmit={(e) => e.preventDefault()}>
            <label>
              Profissional
              <select
                value={profissionalId ?? ""}
                onChange={(e) => {
                  setProfissionalId(e.target.value ? Number(e.target.value) : null);
                  setTipoId(null);
                  setUnidadeId(null);
                  setHorario(null);
                }}
              >
                <option value="">Escolha…</option>
                {(profissionais.data ?? []).map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.nome} — {p.especialidades.join(", ")}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Tipo de consulta
              <select
                value={tipoAtivo ?? ""}
                disabled={!prof.data}
                onChange={(e) => {
                  setTipoId(e.target.value ? Number(e.target.value) : null);
                  setHorario(null);
                }}
              >
                <option value="">Escolha…</option>
                {tipos.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.especialidade} — {t.nome} ({t.duracao_min} min, {formatarPreco(t.preco_centavos)})
                  </option>
                ))}
              </select>
            </label>
            <label>
              Unidade de atendimento
              <select
                value={unidadeAtiva ?? ""}
                disabled={!prof.data}
                onChange={(e) => {
                  setUnidadeId(e.target.value ? Number(e.target.value) : null);
                  setHorario(null);
                }}
              >
                <option value="">Escolha…</option>
                {unidades.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.nome}
                  </option>
                ))}
              </select>
            </label>
            {profissionais.error && <ErroComTentativa erro={profissionais.error} aoTentar={() => profissionais.refetch()} />}
            {prof.error && <ErroComTentativa erro={prof.error} aoTentar={() => prof.refetch()} />}
          </form>
          <div className="horarios-resultado">
            {profissionais.isLoading && <Spinner rotulo="Carregando profissionais…" />}
            {!profissionalId && !profissionais.isLoading && (
              <EstadoVazio titulo="Escolha um profissional para ver os horários livres." />
            )}
            {profissionalId && !prof.data && !prof.error && <Spinner rotulo="Carregando opções…" />}
            {prof.data && tipoAtivo && (
              <div className="cartao">
                <h3>Horários com {prof.data.nome}</h3>
                <SeletorHorarios
                  profissionalId={prof.data.id}
                  tipoConsultaId={tipoAtivo}
                  unidades={unidades}
                  unidadeId={unidadeAtiva}
                  selecionado={horario}
                  aoSelecionar={setHorario}
                />
              </div>
            )}
            {prof.data && horario && (
              <div className="horarios-confirmar">
                <p>
                  <strong>Selecionado:</strong> {formatarDataHora(horario.inicio)} · {nomeUnidade(horario.unidade_id)}
                </p>
                <button className="botao grande" onClick={agendar}>
                  Agendar consulta
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}

/** Landing Page pública (rota `/`). Busca, especialidades, profissionais e
 * horários reais; o fluxo de agendamento em si entra na Fase 5. */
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
      <SecaoHorarios />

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
