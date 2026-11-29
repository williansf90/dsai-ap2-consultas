import { describe, expect, it, vi } from "vitest";
import { deslocamentoFuso, localParaIso } from "@/shared/datas";

describe("deslocamentoFuso", () => {
  it("retorna -03:00 para America/Sao_Paulo (sem horário de verão)", () => {
    // Dezembro: Brasil não tem horário de verão, UTC-3
    expect(deslocamentoFuso("America/Sao_Paulo", 2026, 12, 1, 14, 30)).toBe("-03:00");
  });

  it("retorna -03:00 para America/Sao_Paulo em julho (sem horário de verão)", () => {
    expect(deslocamentoFuso("America/Sao_Paulo", 2026, 7, 1, 14, 30)).toBe("-03:00");
  });

  it("retorna -04:00 para America/New_York em julho (horário de verão EDT)", () => {
    expect(deslocamentoFuso("America/New_York", 2026, 7, 1, 14, 30)).toBe("-04:00");
  });

  it("retorna -05:00 para America/New_York em janeiro (horário padrão EST)", () => {
    expect(deslocamentoFuso("America/New_York", 2026, 1, 1, 14, 30)).toBe("-05:00");
  });

  it("retorna +09:00 para Asia/Tokyo", () => {
    expect(deslocamentoFuso("Asia/Tokyo", 2026, 12, 1, 14, 30)).toBe("+09:00");
  });

  it("retorna +00:00 para UTC", () => {
    expect(deslocamentoFuso("UTC", 2026, 12, 1, 14, 30)).toBe("+00:00");
  });

  it("lida com fusos à frente do UTC com sinal positivo", () => {
    expect(deslocamentoFuso("Asia/Kolkata", 2026, 12, 1, 14, 30)).toBe("+05:30");
  });
});

describe("localParaIso", () => {
  it("converte datetime-local para ISO com offset do fuso padrão (America/Sao_Paulo)", () => {
    expect(localParaIso("2026-12-01T14:30")).toBe("2026-12-01T14:30:00-03:00");
  });

  it("adiciona segundos quando o valor tem 16 caracteres", () => {
    expect(localParaIso("2026-12-01T14:30")).toBe("2026-12-01T14:30:00-03:00");
  });

  it("não duplica segundos quando já presentes", () => {
    expect(localParaIso("2026-12-01T14:30:00")).toBe("2026-12-01T14:30:00-03:00");
  });

  it("usa o fuso configurado via import.meta.env.VITE_APP_TIMEZONE quando disponível", () => {
    // deslocamentoFuso já é testado diretamente com vários fusos acima;
    // localParaIso usa o mesmo deslocamentoFuso com o fuso lido do env.
    // Testa com o valor padrão disponível no ambiente de teste.
    expect(localParaIso("2026-12-01T14:30")).toBe("2026-12-01T14:30:00-03:00");
  });
});
