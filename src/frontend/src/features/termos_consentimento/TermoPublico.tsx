/** Página pública de leitura e aceite/recusa de termo de consentimento.
 *
 * Acessível sem autenticação, via token na URL: /termo/aceitar/:token.
 * Não armazena o token em localStorage/sessionStorage nem imprime no console.
 * A rota não é protegida pelo guard de autenticação.
 */
import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { lerTermoPublico, aceitarTermo, recusarTermo } from "./service";
import type { LeituraPublicaOut } from "./tipos";
import { formatarDataHora } from "@/shared/datas";
import Spinner from "@/shared/ui/Spinner";

type Fase = "carregando" | "leitura" | "sucesso" | "erro";

/** Escapa caracteres HTML para evitar injeção de tags do conteúdo do usuário. */
function escaparHtml(texto: string): string {
  return texto
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

/** Renderiza o conteúdo do termo de forma segura contra XSS.
 *
 * O conteúdo cadastrado na clínica é texto plano ou Markdown simples. Todo o HTML do usuário
 * é escapado; apenas marcação controlada (cabeçalhos, listas, quebras de linha e parágrafos)
 * é convertida em elementos HTML produzidos por este componente, nunca pelo conteúdo do usuário.
 * Não há execução de scripts, atributos de evento nem URLs javascript:.
 */
function renderConteudoSeguro(conteudo: string): string {
  const linhas = conteudo.split("\n");
  let html = "";
  let emLista = false;

  for (const linhaOriginal of linhas) {
    const linha = linhaOriginal.trimEnd();

    // Cabeçalhos markdown (# ... ###### ...)
    const hMatch = linha.match(/^(#{1,6})\s+(.*)$/);
    if (hMatch) {
      if (emLista) {
        html += "</ul>";
        emLista = false;
      }
      const nivel = hMatch[1].length;
      const texto = escaparHtml(hMatch[2].trim());
      html += `<h${nivel}>${texto}</h${nivel}>`;
      continue;
    }

    // Itens de lista (- item ou * item)
    if (linha.match(/^[-*]\s+(.*)$/)) {
      if (!emLista) {
        html += "<ul>";
        emLista = true;
      }
      const texto = escaparHtml(linha.replace(/^[-*]\s+/, "").trim());
      html += `<li>${texto}</li>`;
      continue;
    }

    // Linha em branco encerra lista e vira quebra de parágrafo
    if (linha === "") {
      if (emLista) {
        html += "</ul>";
        emLista = false;
      }
      html += "<br>";
      continue;
    }

    // Parágrafo normal
    if (emLista) {
      html += "</ul>";
      emLista = false;
    }
    html += `<p>${escaparHtml(linha)}</p>`;
  }

  if (emLista) html += "</ul>";
  return html;
}

export default function TermoPublico() {
  const { token } = useParams<{ token?: string }>();
  const navigate = useNavigate();
  const [fase, setFase] = useState<Fase>("carregando");
  const [termo, setTermo] = useState<LeituraPublicaOut | null>(null);
  const [nomeDeclarado, setNomeDeclarado] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [decisaoEmAndamento, setDecisaoEmAndamento] = useState(false);

  useEffect(() => {
    if (!token) {
      setFase("erro");
      setErro("Token não informado.");
      return;
    }
    lerTermoPublico(token)
      .then(setTermo)
      .then(() => setFase("leitura"))
      .catch((e) => {
        setFase("erro");
        setErro((e as Error).message || "Não foi possível carregar o termo.");
      });
  }, [token]);

  function aoAceitar() {
    if (!nomeDeclarado.trim() || !token) return;
    setDecisaoEmAndamento(true);
    setErro(null);
    aceitarTermo(token, { nome_declarado: nomeDeclarado.trim() })
      .then(() => {
        setFase("sucesso");
        setDecisaoEmAndamento(false);
      })
      .catch((e) => {
        setDecisaoEmAndamento(false);
        setErro((e as Error).message || "Não foi possível registrar o aceite.");
      });
  }

  function aoRecusar() {
    if (!nomeDeclarado.trim() || !token) return;
    setDecisaoEmAndamento(true);
    setErro(null);
    recusarTermo(token, { nome_declarado: nomeDeclarado.trim() })
      .then(() => {
        setFase("sucesso");
        setDecisaoEmAndamento(false);
      })
      .catch((e) => {
        setDecisaoEmAndamento(false);
        setErro((e as Error).message || "Não foi possível registrar a recusa.");
      });
  }

  if (fase === "carregando") return <Spinner rotulo="Carregando termo…" />;
  if (fase === "erro") {
    return (
      <section>
        <h1>Erro ao acessar o termo</h1>
        <p role="alert" className="erro">{erro}</p>
        <p className="suave">
          O link pode ser inválido, ter expirado ou já ter sido utilizado. Solicite um novo link à
          clínica.
        </p>
      </section>
    );
  }
  if (fase === "sucesso") {
    return (
      <section>
        <h1>Operação concluída</h1>
        <p className="sucesso">
          Sua decisão foi registrada com sucesso. Obrigado por ler e responder ao termo de
          consentimento.
        </p>
      </section>
    );
  }

  // fase === "leitura"
  return (
    <section>
      <h1>{termo!.titulo}</h1>
      <p className="suave">
        Categoria {termo!.categoria} · Versão {termo!.numero_versao} · Válido até{" "}
        {formatarDataHora(termo!.data_expiracao)}
      </p>

      <div className="cartao">
        <div className="conteudo-termo" data-termo-conteudo>
          {/* O conteúdo do usuário já foi escapado por renderConteudoSeguro; apenas tags geradas por este componente aparecem aqui. */}
          <span dangerouslySetInnerHTML={{ __html: renderConteudoSeguro(termo!.conteudo) }} />
        </div>
      </div>

      <p className="suave">
        Este é o conteúdo integral da versão preservada do termo. Leia atentamente antes de decidir.
      </p>

      {erro && <p role="alert" className="erro">{erro}</p>}

      <form className="formulario" onSubmit={(e) => e.preventDefault()}>
        <label className="campo">
          Nome completo declarado
          <input
            aria-label="Nome completo declarado"
            maxLength={120}
            value={nomeDeclarado}
            onChange={(e) => setNomeDeclarado(e.target.value)}
            placeholder="Informe seu nome completo"
            required
          />
        </label>
        <p className="acoes">
          <button
            type="button"
            onClick={aoAceitar}
            disabled={decisaoEmAndamento || !nomeDeclarado.trim()}
            className="botao"
          >
            {decisaoEmAndamento ? "Registrando…" : "Aceitar termo"}
          </button>
          <button
            type="button"
            onClick={aoRecusar}
            disabled={decisaoEmAndamento || !nomeDeclarado.trim()}
            className="secundario"
          >
            {decisaoEmAndamento ? "Registrando…" : "Recusar termo"}
          </button>
        </p>
        <p className="suave">
          Ao aceitar ou recusar, você declara ter lido o conteúdo acima. O nome informado será
          registrado como identificação declarada (não é validação contra documento oficial).
        </p>
      </form>
    </section>
  );
}
