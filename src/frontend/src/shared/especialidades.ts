import type { NomeIcone } from "@/shared/ui/Icone";

/** Fragmentos de nome (normalizados, sem acento) → ícone do design system.
 * A ordem importa: o primeiro fragmento encontrado no nome vence.
 * Sem correspondência, usa o fallback genérico. */
const POR_FRAGMENTO: [string, NomeIcone][] = [
  ["cardiologia", "coracao"],
  ["clinica geral", "estetoscopio"],
  ["clinica medica", "estetoscopio"],
  ["pediatria", "crianca"],
  ["oftalmologia", "olho"],
  ["odontologia", "dente"],
  ["ortopedia", "osso"],
  ["pneumologia", "pulmao"],
  ["neurologia", "cerebro"],
  ["psiquiatria", "cerebro"],
];

export function iconeDeEspecialidade(nome: string): NomeIcone {
  const chave = nome.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const encontrado = POR_FRAGMENTO.find(([fragmento]) => chave.includes(fragmento));
  return encontrado ? encontrado[1] : "especialidade";
}
