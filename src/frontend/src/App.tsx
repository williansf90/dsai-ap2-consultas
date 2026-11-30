import { Route, Routes } from "react-router-dom";
import AgendaProfissional from "@/features/agenda/AgendaProfissional";
import Disponibilidade from "@/features/agenda/Disponibilidade";
import AgendarRecepcao from "@/features/agendamento/AgendarRecepcao";
import MinhasAvaliacoes from "@/features/avaliacoes/MinhasAvaliacoes";
import MinhasInscricoes from "@/features/espera/MinhasInscricoes";
import Oportunidades from "@/features/espera/Oportunidades";
import PainelEspera from "@/features/espera/PainelEspera";
import MeuPainel from "@/features/painel/MeuPainel";
import Relatorios from "@/features/relatorios/Relatorios";
import Auditoria from "@/features/auditoria/Auditoria";
import FilaDoDia from "@/features/atendimento/FilaDoDia";
import VinculosRecepcao from "@/features/atendimento/VinculosRecepcao";
import ConfirmarAgendamento from "@/features/agendamento/ConfirmarAgendamento";
import MinhasConsultas from "@/features/agendamento/MinhasConsultas";
import Remarcar from "@/features/agendamento/Remarcar";
import Cadastro from "@/features/auth/Cadastro";
import Login from "@/features/auth/Login";
import ResultadosBusca from "@/features/busca/ResultadosBusca";
import Landing from "@/features/landing/Landing";
import PublicoLayout from "@/features/landing/PublicoLayout";
import AdminEspecialidades from "@/features/clinicas/AdminEspecialidades";
import AdminFeriados from "@/features/clinicas/AdminFeriados";
import AdminProfissionais from "@/features/clinicas/AdminProfissionais";
import AdminUnidades from "@/features/clinicas/AdminUnidades";
import PaginaProfissional from "@/features/clinicas/PaginaProfissional";
import AdminConvenios from "@/features/convenios/AdminConvenios";
import CaixaDoDia from "@/features/convenios/CaixaDoDia";
import MeusConvenios from "@/features/convenios/MeusConvenios";
import RepassesAdmin from "@/features/repasses/RepassesAdmin";
import MeusRepasses from "@/features/repasses/MeusRepasses";
import ProntuarioPaciente from "@/features/prontuario/ProntuarioPaciente";
import Salas from "@/features/salas/Salas";
import Recorrencia from "@/features/recorrencia/Recorrencia";
import SerieDetalhe from "@/features/recorrencia/SerieDetalhe";
import PainelChamadas from "@/features/painel/PainelChamadas";
import CentralNotificacoes from "@/features/notificacoes/CentralNotificacoes";
import DashboardEstoque from "@/features/estoque/DashboardEstoque";
import AdminProdutos from "@/features/estoque/AdminProdutos";
import AdminFornecedores from "@/features/estoque/AdminFornecedores";
import SaldosEstoque from "@/features/estoque/SaldosEstoque";
import AdminLotes from "@/features/estoque/AdminLotes";
import MovimentacoesEstoque from "@/features/estoque/MovimentacoesEstoque";
import RequisicoesCompra from "@/features/estoque/RequisicoesCompra";
import PedidosCompra from "@/features/estoque/PedidosCompra";
import RecebimentosCompra from "@/features/estoque/RecebimentosCompra";
import TransferenciasEstoque from "@/features/estoque/TransferenciasEstoque";
import InventariosEstoque from "@/features/estoque/InventariosEstoque";
import KitsEstoque from "@/features/estoque/KitsEstoque";
import ConsumoClinico from "@/features/estoque/ConsumoClinico";
import RelatoriosEstoque from "@/features/estoque/RelatoriosEstoque";
import Faturamento from "@/features/faturamento/Faturamento";
import DashboardIntegracao from "@/features/integracoes/DashboardIntegracao";
import Eventos from "@/features/integracoes/Eventos";
import EventoDetalhe from "@/features/integracoes/EventoDetalhe";
import Tokens from "@/features/integracoes/Tokens";
import Webhooks from "@/features/integracoes/Webhooks";
import Automacoes from "@/features/integracoes/Automacoes";
import Monitoramento from "@/features/integracoes/Monitoramento";
import { AuthProvider } from "@/shared/auth";
import Layout from "@/shared/Layout";
import RotaProtegida from "@/shared/RotaProtegida";
import AnamneseForm from "@/features/anamnese/AnamneseForm";
import AnamneseProfissional from "@/features/anamnese/AnamneseProfissional";
import DocumentosPaciente from "@/features/documentos/DocumentosPaciente";
import ListaTermos from "@/features/termos_consentimento/ListaTermos";
import TermoForm from "@/features/termos_consentimento/TermoForm";
import Disponibilizar from "@/features/termos_consentimento/Disponibilizar";
import TermoPublico from "@/features/termos_consentimento/TermoPublico";
import MinhasSolicitacoes from "@/features/termos_consentimento/MinhasSolicitacoes";
import { useParams } from "react-router-dom";

function TermoFormEditar() {
  const { termoId } = useParams<{ termoId?: string }>();
  return <TermoForm termoId={termoId} />;
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/busca" element={<ResultadosBusca />} />
          <Route path="/profissionais/:id" element={<PaginaProfissional />} />
          <Route path="/login" element={<Login />} />
          <Route path="/cadastro" element={<Cadastro />} />
          <Route element={<RotaProtegida perfis={["paciente"]} destino="/cadastro" />}>
            <Route path="/agendar/confirmar" element={<ConfirmarAgendamento />} />
          </Route>
          <Route element={<RotaProtegida perfis={["paciente"]} />}>
            <Route path="/minhas-consultas" element={<MinhasConsultas />} />
            <Route path="/minhas-consultas/:id/remarcar" element={<Remarcar />} />
            <Route path="/minhas-consultas/:id/anamnese" element={<AnamneseForm />} />
            <Route path="/documentos" element={<DocumentosPaciente />} />
            <Route path="/minhas-solicitacoes" element={<MinhasSolicitacoes />} />
            <Route path="/notificacoes" element={<CentralNotificacoes />} />
            <Route path="/meus-convenios" element={<MeusConvenios />} />
            <Route path="/espera/inscricoes" element={<MinhasInscricoes />} />
            <Route path="/espera/ofertas" element={<Oportunidades />} />
          </Route>
          <Route element={<RotaProtegida perfis={["profissional", "paciente"]} />}>
            <Route path="/painel-profissional" element={<MeuPainel />} />
            <Route path="/profissional/agenda" element={<AgendaProfissional />} />
            <Route path="/profissional/disponibilidade" element={<Disponibilidade />} />
            <Route path="/profissional/avaliacoes" element={<MinhasAvaliacoes />} />
            <Route path="/meus-repasses" element={<MeusRepasses />} />
            <Route path="/prontuario/pacientes/:pacienteId" element={<ProntuarioPaciente />} />
            <Route path="/profissional/consultas/:consultaId/anamnese" element={<AnamneseProfissional />} />
          </Route>
          <Route element={<RotaProtegida perfis={["admin", "recepcao", "profissional"]} />}>
            <Route path="/termos-consentimento" element={<ListaTermos />} />
            <Route path="/termos-consentimento/cadastrar" element={<TermoForm />} />
            <Route path="/termos-consentimento/:termoId/editar" element={<TermoFormEditar />} />
            <Route path="/termos-consentimento/disponibilizar" element={<Disponibilizar />} />
          </Route>
          <Route element={<RotaProtegida perfis={["recepcao", "admin", "profissional"]} />}>
            <Route path="/recepcao/recorrencia" element={<Recorrencia />} />
            <Route path="/recorrencia/series/:serieId" element={<SerieDetalhe />} />
          </Route>
          <Route element={<RotaProtegida perfis={["recepcao", "admin"]} />}>
            <Route path="/recepcao/agendar" element={<AgendarRecepcao />} />
            <Route path="/recepcao/fila" element={<FilaDoDia />} />
            <Route path="/caixa" element={<CaixaDoDia />} />
            <Route path="/recepcao/espera" element={<PainelEspera />} />
            <Route path="/recepcao/salas" element={<Salas gerencia={false} />} />
            <Route path="/painel-chamadas" element={<PainelChamadas />} />
            <Route path="/relatorios" element={<Relatorios />} />
            <Route path="/auditoria" element={<Auditoria />} />
          </Route>
          <Route element={<RotaProtegida perfis={["admin"]} />}>
            <Route path="/admin/unidades" element={<AdminUnidades />} />
            <Route path="/admin/especialidades" element={<AdminEspecialidades />} />
            <Route path="/admin/profissionais" element={<AdminProfissionais />} />
            <Route path="/admin/convenios" element={<AdminConvenios />} />
            <Route path="/repasses" element={<RepassesAdmin />} />
            <Route path="/admin/salas" element={<Salas gerencia />} />
            <Route path="/admin/feriados" element={<AdminFeriados />} />
            <Route path="/admin/recepcao" element={<VinculosRecepcao />} />
          </Route>
          <Route element={<RotaProtegida perfis={["admin", "recepcao", "profissional"]} />}>
            <Route path="/estoque" element={<DashboardEstoque />} />
            <Route path="/estoque/saldos" element={<SaldosEstoque />} />
            <Route path="/estoque/lotes" element={<AdminLotes />} />
            <Route path="/estoque/requisicoes" element={<RequisicoesCompra />} />
            <Route path="/estoque/kits" element={<KitsEstoque />} />
            <Route path="/estoque/consumo" element={<ConsumoClinico />} />
            <Route path="/faturamento" element={<Faturamento />} />
          </Route>
          <Route element={<RotaProtegida perfis={["admin", "recepcao"]} />}>
            <Route path="/estoque/movimentacoes" element={<MovimentacoesEstoque />} />
            <Route path="/estoque/pedidos" element={<PedidosCompra />} />
            <Route path="/estoque/recebimentos" element={<RecebimentosCompra />} />
            <Route path="/estoque/transferencias" element={<TransferenciasEstoque />} />
            <Route path="/estoque/inventarios" element={<InventariosEstoque />} />
            <Route path="/estoque/relatorios" element={<RelatoriosEstoque />} />
          </Route>
          <Route element={<RotaProtegida perfis={["admin"]} />}>
            <Route path="/estoque/produtos" element={<AdminProdutos />} />
            <Route path="/estoque/fornecedores" element={<AdminFornecedores />} />
          </Route>
          <Route element={<RotaProtegida perfis={["admin", "recepcao", "profissional"]} />}>
            <Route path="/integracoes" element={<DashboardIntegracao />} />
            <Route path="/integracoes/eventos" element={<Eventos />} />
            <Route path="/integracoes/eventos/:id" element={<EventoDetalhe />} />
          </Route>
          <Route element={<RotaProtegida perfis={["admin", "recepcao"]} />}>
            <Route path="/integracoes/tokens" element={<Tokens />} />
            <Route path="/integracoes/webhooks" element={<Webhooks />} />
            <Route path="/integracoes/automacoes" element={<Automacoes />} />
          </Route>
          <Route element={<RotaProtegida perfis={["admin"]} />}>
            <Route path="/integracoes/monitoramento" element={<Monitoramento />} />
          </Route>
          <Route path="*" element={<p>Página não encontrada.</p>} />
        </Route>
        <Route element={<PublicoLayout />}>
          <Route path="/" element={<Landing />} />
          <Route path="/termo/aceitar/:token" element={<TermoPublico />} />
        </Route>
      </Routes>
    </AuthProvider>
  );
}
