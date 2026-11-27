import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import SeletorHorarios, { type HorarioLivre } from "@/features/agenda/SeletorHorarios";
import { Estrelas } from "@/features/avaliacoes/Estrelas";
import type { PaginaAvaliacoes } from "@/features/avaliacoes/tipos";
import { api } from "@/shared/api";
import AvatarProfissional from "@/shared/AvatarProfissional";
import { formatarDataHora, formatarPreco } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Icone from "@/shared/ui/Icone";
import Spinner from "@/shared/ui/Spinner";

type Tipo = { id: number; nome: string; duracao_min: number; preco_centavos: number };
export type ProfissionalPublico = {
  id: number;
  nome: string;
  registro: string;
  foto_url: string | null;
  biografia: string;
  especialidades: { id: number; nome: string; tipos: Tipo[] }[];
  unidades: { id: number; nome: string; endereco: string; telefone: string }[];
  nota_media: number | null;
  total_avaliacoes: number;
};

export default function PaginaProfissional() {
  const { id } = useParams();
  const navegar = useNavigate();
  const { data: prof, error } = useQuery({
    queryKey: ["profissional", id],
    queryFn: () => api<ProfissionalPublico>(`/publico/profissionais/${id}`),
  });
  const [tipoId, setTipoId] = useState<number | null>(null);
  const [horario, setHorario] = useState<HorarioLivre | null>(null);
  const [pagina, setPagina] = useState(1);
  const { data: avaliacoes } = useQuery({
    queryKey: ["avaliacoes", id, pagina],
    queryFn: () => api<PaginaAvaliacoes>(`/publico/profissionais/${id}/avaliacoes?pagina=${pagina}`),
    enabled: Boolean(id),
  });

  if (error) return <p className="erro">{(error as Error).message}</p>;
  if (!prof) return <Spinner />;

  const tipos = prof.especialidades.flatMap((e) => e.tipos.map((t) => ({ ...t, especialidade: e.nome })));
  const tipoAtual = tipos.find((t) => t.id === tipoId) ?? tipos[0];

  function continuar() {
    if (!horario || !tipoAtual) return;
    const params = new URLSearchParams({
      profissional: String(prof!.id),
      tipo: String(tipoAtual.id),
      unidade: String(horario.unidade_id),
      inicio: horario.inicio,
    });
    navegar(`/agendar/confirmar?${params}`);
  }

  return (
    <section>
      <article className="cartao">
        <div className="perfil-topo">
          <AvatarProfissional nome={prof.nome} fotoUrl={prof.foto_url} tamanho={88} />
          <div>
            <h1>{prof.nome}</h1>
            <p className="suave">{prof.registro}</p>
            <p>{prof.especialidades.map((e) => e.nome).join(", ")}</p>
          </div>
        </div>
        {prof.biografia && <p>{prof.biografia}</p>}
        <h2>Onde atende</h2>
        <ul className="unidades-lista">
          {prof.unidades.map((u) => (
            <li key={u.id}>
              <span className="unidade-nome">
                <Icone nome="localizacao" tamanho={16} />
                <strong>{u.nome}</strong>
              </span>
              <span className="suave">
                {u.endereco} · {u.telefone}
              </span>
            </li>
          ))}
        </ul>
      </article>
      <article className="cartao">
        <h2>Horários livres</h2>
        <label>
          Tipo de consulta
          <select
            value={tipoAtual?.id ?? ""}
            onChange={(e) => {
              setTipoId(Number(e.target.value));
              setHorario(null);
            }}
          >
            {tipos.map((t) => (
              <option key={t.id} value={t.id}>
                {t.especialidade} — {t.nome} ({t.duracao_min} min, {formatarPreco(t.preco_centavos)})
              </option>
            ))}
          </select>
        </label>
        {tipoAtual && (
          <SeletorHorarios
            profissionalId={prof.id}
            tipoConsultaId={tipoAtual.id}
            unidades={prof.unidades}
            selecionado={horario}
            aoSelecionar={setHorario}
          />
        )}
        {horario && (
          <p className="acoes">
            <span>Selecionado: {formatarDataHora(horario.inicio)}</span>
            <button onClick={continuar}>Continuar</button>
          </p>
        )}
      </article>
      <article className="cartao">
        <h2>Avaliações</h2>
        {prof.total_avaliacoes === 0 ? (
          <EstadoVazio titulo="Este profissional ainda não possui avaliações." />
        ) : (
          <>
            <p className="acoes">
              <Estrelas nota={prof.nota_media ?? 0} />
              <strong>Nota média {prof.nota_media?.toFixed(1)}</strong>
              <span className="suave">
                {prof.total_avaliacoes} {prof.total_avaliacoes === 1 ? "avaliação" : "avaliações"}
              </span>
            </p>
            {(avaliacoes?.itens ?? []).map((a) => (
              <div key={a.id} className="avaliacao-item">
                <p className="acoes">
                  <Estrelas nota={a.nota} rotulo={false} />
                  <span className="suave">
                    {a.autor} · {formatarDataHora(a.criado_em)}
                  </span>
                </p>
                {a.comentario && <p>{a.comentario}</p>}
              </div>
            ))}
            {avaliacoes && avaliacoes.paginas > 1 && (
              <p className="acoes">
                <button className="secundario" disabled={pagina <= 1} onClick={() => setPagina(pagina - 1)}>
                  Anterior
                </button>
                <span className="suave">
                  Página {avaliacoes.pagina} de {avaliacoes.paginas}
                </span>
                <button className="secundario" disabled={pagina >= avaliacoes.paginas} onClick={() => setPagina(pagina + 1)}>
                  Próxima
                </button>
              </p>
            )}
          </>
        )}
      </article>
    </section>
  );
}
