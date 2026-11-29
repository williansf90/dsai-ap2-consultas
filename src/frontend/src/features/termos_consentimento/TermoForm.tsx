/** Formulário de cadastro e edição de modelo de termo de consentimento.
 *
 * Modo "criar": POST /api/termos-consentimento.
 * Modo "editar": PATCH /api/termos-consentimento/:id (cria nova versão imutável).
 * Perfis autorizados: admin, recepcao, profissional.
 */
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, useEffect, useMemo } from "react";
import { useNavigate } from "react-router-dom";
import { obterTermo, criarTermo, editarTermo } from "./service";
import type { TermoConsentimentoCreate, TermoConsentimentoUpdate } from "./tipos";
import EstadoVazio from "@/shared/ui/EstadoVazio";
import Spinner from "@/shared/ui/Spinner";

type Modo = "criar" | "editar";

export default function TermoForm({ termoId }: { termoId?: string } = {}) {
  const navigate = useNavigate();
  const modo = useMemo<Modo>(() => (termoId ? "editar" : "criar"), [termoId]);
  const [categoria, setCategoria] = useState("");
  const [unidadeId, setUnidadeId] = useState("");
  const [numeroVersao, setNumeroVersao] = useState("");
  const [titulo, setTitulo] = useState("");
  const [conteudo, setConteudo] = useState("");
  const [ativo, setAtivo] = useState(true);
  const [erroLocal, setErroLocal] = useState<string | null>(null);

  const termoIdNumero = termoId ? Number(termoId) : null;

  const { data: termoExistente, isLoading, error } = useQuery({
    queryKey: ["termo", termoIdNumero],
    queryFn: () => obterTermo(termoIdNumero!),
    enabled: Boolean(termoIdNumero),
  });

  useEffect(() => {
    if (modo === "editar" && termoExistente) {
      setCategoria(termoExistente.versao_atual?.categoria ?? "");
      setUnidadeId(String(termoExistente.unidade_id));
      setNumeroVersao(termoExistente.versao_atual?.numero_versao ?? "");
      setTitulo(termoExistente.versao_atual?.titulo ?? "");
      setConteudo(termoExistente.versao_atual?.conteudo ?? "");
      setAtivo(termoExistente.ativo);
    } else if (modo === "criar") {
      setCategoria("");
      setUnidadeId("");
      setNumeroVersao("");
      setTitulo("");
      setConteudo("");
      setAtivo(true);
    }
  }, [modo, termoExistente]);

  const salvar = useMutation({
    mutationFn: () => {
      const dados: TermoConsentimentoCreate | TermoConsentimentoUpdate = {
        categoria,
        unidade_id: Number(unidadeId),
        numero_versao: numeroVersao,
        titulo,
        conteudo,
        ativo,
      };
      if (modo === "criar") {
        return criarTermo(dados as TermoConsentimentoCreate);
      }
      return editarTermo(termoIdNumero!, dados as TermoConsentimentoUpdate);
    },
    onSuccess: () => {
      navigate("/termos-consentimento");
    },
  });

  if (isLoading) return <Spinner rotulo="Carregando termo…" />;
  if (error && modo === "editar") {
    return (
      <EstadoVazio
        titulo="Termo não encontrado."
        descricao="O modelo informado não existe ou você não tem acesso a ele."
        acao={<button className="botao-secundario" onClick={() => navigate("/termos-consentimento")}>Voltar à listagem</button>}
      />
    );
  }

  function aoSubmeter(e: React.FormEvent) {
    e.preventDefault();
    setErroLocal(null);
    if (!categoria.trim()) {
      setErroLocal("Informe a categoria.");
      return;
    }
    if (!unidadeId.trim()) {
      setErroLocal("Informe a unidade.");
      return;
    }
    if (!numeroVersao.trim()) {
      setErroLocal("Informe o número da versão.");
      return;
    }
    if (!titulo.trim()) {
      setErroLocal("Informe o título.");
      return;
    }
    if (!conteudo.trim()) {
      setErroLocal("Informe o conteúdo do termo.");
      return;
    }
    salvar.mutate();
  }

  return (
    <section>
      <h1>{modo === "criar" ? "Cadastrar termo de consentimento" : "Editar termo de consentimento"}</h1>
      <p className="suave">
        {modo === "criar"
          ? "Crie um novo modelo de termo. A versão será imutável após o cadastro."
          : "Edite o modelo. Uma nova versão imutável será criada; a versão anterior permanece preservada."}
      </p>

      {erroLocal && (
        <p role="alert" className="erro">{erroLocal}</p>
      )}
      {salvar.isError && (
        <p role="alert" className="erro">
          {(salvar.error as Error).message}
        </p>
      )}

      <form className="formulario" onSubmit={aoSubmeter}>
        <label className="campo">
          Categoria
          <input
            aria-label="Categoria"
            maxLength={50}
            value={categoria}
            onChange={(e) => setCategoria(e.target.value)}
            placeholder="Ex.: consentimento"
            required
          />
        </label>
        <label className="campo">
          Unidade
          <input
            aria-label="Unidade"
            type="number"
            value={unidadeId}
            onChange={(e) => setUnidadeId(e.target.value)}
            placeholder="ID da unidade"
            required
          />
        </label>
        <label className="campo">
          Número da versão
          <input
            aria-label="Número da versão"
            maxLength={20}
            value={numeroVersao}
            onChange={(e) => setNumeroVersao(e.target.value)}
            placeholder="Ex.: 1.0"
            required
          />
        </label>
        <label className="campo">
          Título
          <input
            aria-label="Título"
            maxLength={200}
            value={titulo}
            onChange={(e) => setTitulo(e.target.value)}
            placeholder="Ex.: Termo de Uso de Imagem"
            required
          />
        </label>
        <label className="campo">
          Conteúdo
          <textarea
            aria-label="Conteúdo"
            value={conteudo}
            onChange={(e) => setConteudo(e.target.value)}
            placeholder="Descreva o conteúdo do termo de consentimento."
            required
          />
        </label>
        <label className="campo">
          <input
            type="checkbox"
            checked={ativo}
            onChange={(e) => setAtivo(e.target.checked)}
          />
          Ativo (pode ser disponibilizado a pacientes)
        </label>
        <p className="acoes">
          <button type="submit" disabled={salvar.isPending} className="botao">
            {salvar.isPending ? "Salvando…" : modo === "criar" ? "Cadastrar termo" : "Salvar versão"}
          </button>
          <button
            type="button"
            className="secundario"
            onClick={() => navigate("/termos-consentimento")}
            disabled={salvar.isPending}
          >
            Cancelar
          </button>
        </p>
        {salvar.isSuccess && (
          <p role="status" className="sucesso">
            Termo {modo === "criar" ? "cadastrado com sucesso." : "atualizado com sucesso."}
          </p>
        )}
      </form>
    </section>
  );
}
