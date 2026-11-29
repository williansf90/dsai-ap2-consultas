import { useCallback, useEffect, useSyncExternalStore } from "react";

const CHAVE_LOCALSTORAGE = "mc-tema";
export type Tema = "claro" | "escuro";

const TEMA_PADRAO: Tema = "claro";

/** Lê a preferência de tema salva no localStorage, se houver uma válida. */
export function lerTemaSalvo(): Tema | null {
  try {
    const valor = localStorage.getItem(CHAVE_LOCALSTORAGE);
    if (valor === "claro" || valor === "escuro") return valor;
  } catch {
    // localStorage indisponível ou bloqueado: ignora silenciosamente.
  }
  return null;
}

/** Grava a preferência de tema no localStorage. */
export function salvarTema(tema: Tema): void {
  try {
    localStorage.setItem(CHAVE_LOCALSTORAGE, tema);
  } catch {
    // localStorage indisponível ou bloqueado: ignora silenciosamente.
  }
}

/** Aplica o atributo data-tema (e consequentemente o color-scheme nativo)
 * no elemento raiz do documento. */
export function aplicarTemaNoDOM(tema: Tema): void {
  if (typeof document === "undefined") return;
  document.documentElement.setAttribute("data-tema", tema);
}

// ---------- store centralizada ----------

/** Tema atualmente ativo, compartilhado por todas as instâncias do hook. */
export let temaAtual: Tema = TEMA_PADRAO;
const ouvintes = new Set<() => void>();

/** Redefine o tema atual (útil para testes). */
export function definirTema(tema: Tema): void {
  temaAtual = tema;
  aplicarTemaNoDOM(tema);
}

/** Re-lê a preferência do localStorage e sincroniza o store com ela.
 * Útil para re-inicialização após alterações externas no armazenamento. */
export function reinicializarTema(): void {
  const salvo = lerTemaSalvo();
  if (salvo) {
    temaAtual = salvo;
    aplicarTemaNoDOM(salvo);
  } else if (temaAtual !== TEMA_PADRAO) {
    temaAtual = TEMA_PADRAO;
    aplicarTemaNoDOM(TEMA_PADRAO);
  }
}

// Inicializa sincronamente da preferência salva, respeitando a
// indisponibilidade do localStorage. Assim o primeiro render já espelha o
// tema salvo, sem depender de useEffect.
try {
  const salvo = lerTemaSalvo();
  if (salvo) temaAtual = salvo;
} catch {
  // mantém o padrão claro
}

function notificar() {
  for (const ouvinte of ouvintes) ouvinte();
}

/** Hook centralizado de gerenciamento de tema.
 *
 * Usa `useSyncExternalStore` sobre um store de nível de módulo, de modo que
 * todos os controles montados compartilhem o mesmo estado e reflitam
 * imediatamente qualquer alteração — incluindo aquela originada em outra aba
 * via evento `storage`.
 *
 * - Tema claro é o padrão quando nada está salvo.
 * - A preferência é lida e gravada em localStorage.
 * - O atributo data-tema é aplicado em document.documentElement, que o CSS
 *   usa para ativar o tema escuro.
 */
export function useTema() {
  const tema = useSyncExternalStore(
    (callback) => {
      ouvintes.add(callback);
      return () => ouvintes.delete(callback);
    },
    () => temaAtual,
    () => temaAtual,
  );

  // Garante que o atributo data-tema condiz com o tema ativo no DOM.
  // Se ainda não há preferência salva, grava o padrão para persistir.
  useEffect(() => {
    if (tema === TEMA_PADRAO && lerTemaSalvo() === null) {
      salvarTema(TEMA_PADRAO);
    }
    aplicarTemaNoDOM(tema);
  }, [tema]);

  // Sincroniza mudanças originadas em outras abas/janelas.
  useEffect(() => {
    function aoMudarStorage(evento: StorageEvent) {
      // Limpeza completa do armazenamento (event.key === null)
      if (evento.key === null) {
        if (temaAtual !== TEMA_PADRAO) {
          temaAtual = TEMA_PADRAO;
          aplicarTemaNoDOM(TEMA_PADRAO);
          notificar();
        }
        return;
      }

      if (evento.key !== CHAVE_LOCALSTORAGE) return;

      const salvo = lerTemaSalvo();
      if (salvo === null) {
        // Preferência removida ou inválida: restaura tema claro
        if (temaAtual !== TEMA_PADRAO) {
          temaAtual = TEMA_PADRAO;
          aplicarTemaNoDOM(TEMA_PADRAO);
          notificar();
        }
        return;
      }

      if (salvo !== temaAtual) {
        temaAtual = salvo;
        aplicarTemaNoDOM(salvo);
        notificar();
      }
    }
    window.addEventListener("storage", aoMudarStorage);
    return () => window.removeEventListener("storage", aoMudarStorage);
  }, []);

  const alternarTema = useCallback(() => {
    const novo: Tema = tema === "claro" ? "escuro" : "claro";
    temaAtual = novo;
    salvarTema(novo);
    aplicarTemaNoDOM(novo);
    notificar();
  }, [tema]);

  return { tema, alternarTema };
}
