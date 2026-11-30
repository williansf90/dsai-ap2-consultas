"""Importa os modelos de todos os módulos para o Alembic e para os testes."""
from app.agenda import models as agenda_models  # noqa: F401
from app.anamnese import models as anamnese_models  # noqa: F401
from app.agendamento import models as agendamento_models  # noqa: F401
from app.atendimento import models as atendimento_models  # noqa: F401
from app.auditoria import models as auditoria_models  # noqa: F401
from app.avaliacoes import models as avaliacoes_models  # noqa: F401
from app.espera import models as espera_models  # noqa: F401
from app.estoque import models as estoque_models  # noqa: F401
from app.faturamento import models as faturamento_models  # noqa: F401
from app.integracoes import models as integracoes_models  # noqa: F401
from app.lembretes import models as lembretes_models  # noqa: F401
from app.auth import models as auth_models  # noqa: F401
from app.clinicas import models as clinicas_models  # noqa: F401
from app.convenios import models as convenios_models  # noqa: F401
from app.documentos import models as documentos_models  # noqa: F401
from app.notificacoes import models as notificacoes_models  # noqa: F401
from app.recorrencia import models as recorrencia_models  # noqa: F401
from app.termos_consentimento import models as termos_consentimento_models  # noqa: F401
from app.painel import models as painel_models  # noqa: F401
from app.repasses import models as repasses_models  # noqa: F401
from app.salas import models as salas_models  # noqa: F401
from app.core.db import Base

__all__ = ["Base"]
