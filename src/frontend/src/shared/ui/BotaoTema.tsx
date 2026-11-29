import { useTema } from "@/shared/tema";
import Icone from "@/shared/ui/Icone";

/** Botão de alternância de tema visual (claro/escuro).
 *
 * Acessível por teclado (elemento <button> nativo), com nome acessível
 * (aria-label) que diz o que acontecerá ao clicar, e estado identificável
 * (aria-pressed) que indica se o tema escuro está ativo. O ícone tem rótulo
 * para leitores de tela.
 *
 * Um único mecanismo centralizado: useTema, que persiste a escolha em
 * localStorage e aplica o atributo data-tema no elemento raiz. */
export default function BotaoTema() {
  const { tema, alternarTema } = useTema();
  const escuro = tema === "escuro";

  return (
    <button
      className="secundario botao-tema"
      onClick={(e) => {
        e.stopPropagation();
        alternarTema();
      }}
      aria-pressed={escuro}
      aria-label={escuro ? "Alternar para o tema claro" : "Alternar para o tema escuro"}
      title={escuro ? "Tema escuro ativo" : "Tema claro ativo"}
    >
      <Icone
        nome={escuro ? "sol" : "lua"}
        rotulo={escuro ? "Tema escuro ativo" : "Tema claro ativo"}
        tamanho={18}
      />
      <span className="suave">{escuro ? "Escuro" : "Claro"}</span>
    </button>
  );
}
