import { Link } from "react-router-dom";

const PASSOS = [
  { titulo: "Encontre um profissional", texto: "Busque por especialidade, unidade ou nome e conheça os profissionais da clínica." },
  { titulo: "Escolha um horário", texto: "Veja os horários livres em tempo real e escolha o que cabe na sua rotina." },
  { titulo: "Crie sua conta ou entre", texto: "Para agendar, basta ter uma conta de paciente. Leva menos de um minuto." },
  { titulo: "Confirme sua consulta", texto: "Revise os dados e confirme. Pronto: sua consulta está marcada." },
];

/** Landing Page pública (rota `/`). Nesta fase: estrutura e navegação; busca,
 * especialidades, profissionais e horários reais entram nas Fases 3 e 4 — sem
 * dados fictícios, apenas estados temporários neutros. */
export default function Landing() {
  return (
    <div className="landing">
      <section id="inicio" className="hero">
        <div className="secao-interna">
          <h1>Sua saúde merece cuidado e praticidade.</h1>
          <p className="hero-subtitulo">
            Encontre profissionais, consulte horários disponíveis e agende sua próxima consulta.
          </p>
          <div className="placeholder-area">
            <p>A busca por especialidade, unidade, profissional e data será integrada na próxima etapa.</p>
            <Link to="/busca" className="botao grande">
              Buscar profissionais
            </Link>
          </div>
        </div>
      </section>

      <section id="especialidades" className="secao">
        <div className="secao-interna">
          <h2 className="secao-titulo">Especialidades</h2>
          <p className="secao-subtitulo">Conheça as áreas de atendimento disponíveis na clínica.</p>
          <div className="placeholder-area">
            <p>As especialidades da clínica aparecerão aqui.</p>
          </div>
        </div>
      </section>

      <section id="profissionais" className="secao secao-alt">
        <div className="secao-interna">
          <h2 className="secao-titulo">Profissionais</h2>
          <p className="secao-subtitulo">Quem atende, onde atende e como foi avaliado por outros pacientes.</p>
          <div className="placeholder-area">
            <p>Os profissionais e suas avaliações reais aparecerão aqui.</p>
          </div>
        </div>
      </section>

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
