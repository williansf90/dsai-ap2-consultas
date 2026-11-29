import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { Consulta } from "@/features/agendamento/tipos";
import { ROTULO_STATUS } from "@/features/agendamento/tipos";
import { api, apiDownload, salvarBlob } from "@/shared/api";
import { useAuth } from "@/shared/auth";
import { formatarDataHora } from "@/shared/datas";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Paginacao from "@/shared/ui/Paginacao";
import Spinner from "@/shared/ui/Spinner";
import {
  CATEGORIAS,
  ROTULOS_CATEGORIA,
  formatarTamanho,
  validarArquivoLocal,
  type Categoria,
  type Documento,
  type PaginaDocumentos,
} from "./tipos";

type MinhasConsultas = { proximas: Consulta[]; passadas: Consulta[] };

/** Formulário de envio do paciente: arquivo + título + categoria + consulta opcional. */
function FormularioEnvio({ aoEnviar }: { aoEnviar: () => void }) {
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [titulo, setTitulo] = useState("");
  const [categoria, setCategoria] = useState<Categoria>("exames");
  const [consultaId, setConsultaId] = useState("");
  const [erroLocal, setErroLocal] = useState<string | null>(null);
  // trocar a chave limpa o input de arquivo (não controlado) após o envio
  const [envio, setEnvio] = useState(0);

  const { data: minhas } = useQuery({
    queryKey: ["minhas-consultas"],
    queryFn: () => api<MinhasConsultas>("/consultas/minhas"),
  });
  const consultas = [...(minhas?.proximas ?? []), ...(minhas?.passadas ?? [])];

  const enviar = useMutation({
    mutationFn: () => {
      const dados = new FormData();
      dados.append("arquivo", arquivo!);
      dados.append("titulo", titulo);
      dados.append("categoria", categoria);
      if (consultaId) dados.append("consulta_id", consultaId);
      return api<Documento>("/documentos", { method: "POST", body: dados });
    },
    onSuccess: () => {
      setArquivo(null);
      setTitulo("");
      setConsultaId("");
      setErroLocal(null);
      setEnvio((n) => n + 1);
      aoEnviar();
    },
  });

  function aoSubmeter() {
    const problema = validarArquivoLocal(arquivo);
    if (problema) {
      setErroLocal(problema);
      return;
    }
    if (!titulo.trim()) {
      setErroLocal("Informe o título do documento.");
      return;
    }
    setErroLocal(null);
    enviar.mutate();
  }

  return (
    <div className="cartao documento-formulario">
      <h2>Enviar documento</h2>
      <div className="relatorio-filtros">
        <label className="campo">
          Arquivo (PDF, JPG, JPEG ou PNG, até 10 MB)
          <input
            key={envio}
            type="file"
            aria-label="Arquivo"
            accept=".pdf,.jpg,.jpeg,.png"
            onChange={(e) => setArquivo(e.target.files?.[0] ?? null)}
          />
        </label>
        <label className="campo">
          Título
          <input
            type="text"
            aria-label="Título"
            maxLength={200}
            value={titulo}
            onChange={(e) => setTitulo(e.target.value)}
            placeholder="Ex.: Hemograma de novembro"
          />
        </label>
        <label className="campo">
          Categoria
          <select aria-label="Categoria" value={categoria} onChange={(e) => setCategoria(e.target.value as Categoria)}>
            {CATEGORIAS.map((valor) => (
              <option key={valor} value={valor}>
                {ROTULOS_CATEGORIA[valor]}
              </option>
            ))}
          </select>
        </label>
        <label className="campo">
          Consulta (opcional)
          <select aria-label="Consulta" value={consultaId} onChange={(e) => setConsultaId(e.target.value)}>
            <option value="">Sem vínculo com consulta</option>
            {consultas.map((consulta) => (
              <option key={consulta.id} value={String(consulta.id)}>
                {formatarDataHora(consulta.inicio)} · {ROTULO_STATUS[consulta.status] ?? consulta.status}
              </option>
            ))}
          </select>
        </label>
      </div>
      <p className="acoes">
        <button disabled={enviar.isPending} onClick={aoSubmeter}>
          {enviar.isPending ? "Enviando…" : "Enviar documento"}
        </button>
      </p>
      {erroLocal && (
        <p role="alert" className="erro">
          {erroLocal}
        </p>
      )}
      {enviar.error && (
        <p role="alert" className="erro">
          {(enviar.error as Error).message}
        </p>
      )}
      {enviar.isSuccess && (
        <p role="status" className="sucesso">
          Documento enviado com sucesso.
        </p>
      )}
    </div>
  );
}

/** Item da lista com o botão de download do próprio paciente. */
function ItemDocumento({ documento, aoBaixar }: { documento: Documento; aoBaixar: (id: number) => void }) {
  return (
    <li className="cartao">
      <p className="fila-topo">
        <strong>{documento.titulo}</strong>
        <span className="badge">{ROTULOS_CATEGORIA[documento.categoria] ?? documento.categoria}</span>
      </p>
      <p className="suave">
        {formatarDataHora(documento.criado_em)} · {formatarTamanho(documento.tamanho)} ·{" "}
        {documento.nome_arquivo}
      </p>
      {documento.consulta && (
        <p className="suave">
          Consulta de {formatarDataHora(documento.consulta.inicio)} ·{" "}
          {ROTULO_STATUS[documento.consulta.status] ?? documento.consulta.status}
        </p>
      )}
      <p className="acoes">
        <button className="secundario" onClick={() => aoBaixar(documento.id)}>
          Baixar
        </button>
      </p>
    </li>
  );
}

/** Meus documentos: envio, lista com filtro por categoria, paginação e download. */
export default function DocumentosPaciente() {
  const { usuario } = useAuth();
  const pacienteId = usuario?.id;
  const queryClient = useQueryClient();
  const [categoria, setCategoria] = useState("");
  const [pagina, setPagina] = useState(1);
  const [erroDownload, setErroDownload] = useState<string | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ["documentos", "paciente", pacienteId, categoria, pagina],
    queryFn: () => {
      const params = new URLSearchParams({ pagina: String(pagina) });
      if (categoria) params.set("categoria", categoria);
      return api<PaginaDocumentos>(`/documentos/paciente/${pacienteId}?${params}`);
    },
    enabled: Number.isFinite(pacienteId),
  });

  function aoBaixar(id: number) {
    setErroDownload(null);
    apiDownload(`/documentos/${id}/arquivo`)
      .then(({ blob, nomeArquivo }) => salvarBlob(blob, nomeArquivo))
      .catch((e) => setErroDownload((e as Error).message));
  }

  return (
    <section>
      <h1>Meus documentos</h1>
      <p className="suave">
        Envie exames, laudos, encaminhamentos e receitas externas para o seu prontuário. O profissional que atende
        você poderá visualizá-los durante as consultas.
      </p>

      {usuario && (
        <FormularioEnvio
          aoEnviar={() => {
            setPagina(1);
            queryClient.invalidateQueries({ queryKey: ["documentos", "paciente"] });
          }}
        />
      )}

      <div className="relatorio-filtros">
        <label className="campo">
          Filtrar por categoria
          <select
            aria-label="Filtrar por categoria"
            value={categoria}
            onChange={(e) => {
              setCategoria(e.target.value);
              setPagina(1);
            }}
          >
            <option value="">Todas as categorias</option>
            {CATEGORIAS.map((valor) => (
              <option key={valor} value={valor}>
                {ROTULOS_CATEGORIA[valor]}
              </option>
            ))}
          </select>
        </label>
      </div>

      {erroDownload && (
        <p role="alert" className="erro">
          {erroDownload}
        </p>
      )}

      {isLoading && <Spinner />}
      {error && (
        <p role="alert" className="erro">
          {(error as Error).message}
        </p>
      )}

      {data && data.total === 0 && (
        <EstadoVazio
          titulo="Nenhum documento enviado."
          descricao="Use o formulário acima para anexar exames, laudos e outros documentos ao seu prontuário."
        />
      )}

      {data && data.total > 0 && (
        <>
          <ul className="documentos-lista">
            {data.itens.map((documento) => (
              <ItemDocumento key={documento.id} documento={documento} aoBaixar={aoBaixar} />
            ))}
          </ul>
          <Paginacao
            pagina={data.pagina}
            paginas={data.paginas}
            aoMudar={setPagina}
            resumo={`${data.total} documento(s) — página ${data.pagina} de ${data.paginas}`}
          />
        </>
      )}
    </section>
  );
}
