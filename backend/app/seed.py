from __future__ import annotations

from datetime import date
from decimal import Decimal

import bcrypt
from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import (
    Company,
    CompanyStatus,
    Project,
    ProjectMembership,
    ProjectStatus,
    Requirement,
    RequirementPriority,
    RequirementStatus,
    RequirementType,
    User,
    UserRole,
)

DEMO_COMPANY = "LabWare Solutions"
DEV_PASSWORD = "password123"


def _hash(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def seed() -> None:
    session = SessionLocal()
    try:
        if session.scalar(select(Company).where(Company.name == DEMO_COMPANY)):
            print(f"Seed skipped — company '{DEMO_COMPANY}' already exists.")
            return

        pw = _hash(DEV_PASSWORD)  

        company = Company(name=DEMO_COMPANY, status=CompanyStatus.active)

        ana = User(name="Ana Gestora", email="ana@labware.dev", password_hash=pw)
        bruno = User(name="Bruno Analista", email="bruno@labware.dev", password_hash=pw)
        carla = User(name="Carla Desenvolvedora", email="carla@labware.dev", password_hash=pw)
        daniel = User(name="Daniel Cliente", email="daniel@cliente.com", password_hash=pw)
        eduardo = User(name="Eduardo Cliente", email="eduardo@cliente.com", password_hash=pw)
        felipe = User(name="Felipe Novato", email="felipe@labware.dev", password_hash=pw)
        company.users = [ana, bruno, carla, daniel, eduardo, felipe]

        portal = Project(
            name="Portal do Cliente",
            description="Portal web para clientes acompanharem seus projetos e requisitos.",
            status=ProjectStatus.active,
            manager="Ana Gestora",
            sponsor="Roberto Mendes (Diretor de Operações)",
            contact_email="roberto.mendes@cliente.com",
            contact_phone="+55 11 98765-4321",
            expected_start_date=date(2026, 1, 15),
            expected_end_date=date(2026, 7, 31),
            expected_savings=Decimal("120000.00"),
            estimated_costs=Decimal("85000.00"),
            problem=(
                "Clientes não têm visibilidade do andamento de seus projetos e "
                "dependem de e-mails e ligações para obter status, gerando retrabalho "
                "e insatisfação."
            ),
            objective=(
                "Disponibilizar um portal web onde o cliente acompanha em tempo real "
                "o status dos seus projetos e requisitos, reduzindo solicitações manuais."
            ),
            goals_metrics=(
                "Reduzir em 40% os chamados de status no primeiro trimestre após o "
                "lançamento; atingir NPS de pelo menos 70 entre os clientes ativos."
            ),
            expected_deliverables=(
                "Portal web responsivo, autenticação segura, painel de acompanhamento "
                "de requisitos e relatórios exportáveis."
            ),
        )
        portal.memberships = [
            ProjectMembership(user=ana, role=UserRole.admin),
            ProjectMembership(user=bruno, role=UserRole.analyst),
            ProjectMembership(user=carla, role=UserRole.developer),
            ProjectMembership(user=daniel, role=UserRole.client),
        ]
        portal.requirements = [
            Requirement(
                code="RF01",
                title="Autenticação via e-mail e senha",
                description="Usuário deve autenticar com e-mail e senha válidos, recebendo um token JWT.",
                type=RequirementType.functional,
                status=RequirementStatus.approved,
                priority=RequirementPriority.high,
                author=bruno,
                actor="Cliente",
                acceptance_criteria=(
                    "Dado um e-mail e senha válidos, o usuário recebe um token JWT e "
                    "acessa o portal; credenciais inválidas retornam mensagem de erro "
                    "sem revelar qual campo está incorreto."
                ),
            ),
            Requirement(
                code="RF02",
                title="Recuperação de senha",
                description="Usuário deve poder solicitar redefinição de senha por e-mail.",
                type=RequirementType.functional,
                status=RequirementStatus.in_review,
                priority=RequirementPriority.medium,
                author=bruno,
                actor="Cliente",
                acceptance_criteria=(
                    "Ao solicitar a redefinição, o usuário recebe um e-mail com link "
                    "válido por 30 minutos; após redefinir, a senha antiga deixa de funcionar."
                ),
                dependencies="Depende de RF01 (autenticação) e de serviço de envio de e-mail.",
            ),
            Requirement(
                code="RNF01",
                title="Tempo de resposta inferior a 2 segundos",
                description="As telas principais devem responder em até 2s sob carga normal.",
                type=RequirementType.non_functional,
                status=RequirementStatus.draft,
                priority=RequirementPriority.medium,
                author=bruno,
                actor="Cliente",
                acceptance_criteria=(
                    "Sob carga normal (até 200 usuários simultâneos), 95% das "
                    "requisições às telas principais respondem em até 2 segundos."
                ),
            ),
            Requirement(
                code="RB01",
                title="Bloqueio após 5 tentativas de login",
                description="A conta é bloqueada por 15 minutos após 5 tentativas inválidas.",
                type=RequirementType.business_rule,
                status=RequirementStatus.changes_requested,
                priority=RequirementPriority.high,
                author=ana,
                actor="Administrador do sistema",
                acceptance_criteria=(
                    "Após 5 tentativas de login malsucedidas consecutivas, a conta é "
                    "bloqueada por 15 minutos e o usuário é notificado do tempo restante."
                ),
                business_rules=(
                    "O contador de tentativas é zerado após um login bem-sucedido ou "
                    "ao expirar a janela de bloqueio de 15 minutos."
                ),
                dependencies="Depende de RF01 (autenticação).",
            ),
        ]

        mobile = Project(
            name="App Mobile de Vendas",
            description="Aplicativo mobile para a equipe de vendas registrar pedidos em campo.",
            status=ProjectStatus.active,
            manager="Ana Gestora",
            sponsor="Patrícia Lima (Gerente Comercial)",
            contact_email="patricia.lima@cliente.com",
            contact_phone="+55 21 91234-5678",
            expected_start_date=date(2026, 3, 1),
            expected_end_date=date(2026, 9, 30),
            expected_savings=Decimal("200000.00"),
            estimated_costs=Decimal("140000.00"),
            problem=(
                "A equipe de vendas registra pedidos em papel durante visitas e "
                "redigita os dados no escritório, causando atrasos e erros de digitação."
            ),
            objective=(
                "Permitir o registro de pedidos diretamente no celular, inclusive sem "
                "conexão, com sincronização automática ao retornar a área coberta."
            ),
            goals_metrics=(
                "Reduzir o tempo médio de fechamento de pedido de 2 dias para menos de "
                "4 horas; eliminar a redigitação manual em 100% dos pedidos de campo."
            ),
            expected_deliverables=(
                "Aplicativo Android com modo offline, mecanismo de sincronização e "
                "painel de pedidos integrado ao ERP de vendas."
            ),
        )
        mobile.memberships = [
            ProjectMembership(user=ana, role=UserRole.admin),
            ProjectMembership(user=bruno, role=UserRole.analyst),
            ProjectMembership(user=eduardo, role=UserRole.client),
        ]
        mobile.requirements = [
            Requirement(
                code="RF01",
                title="Cadastro de pedidos offline",
                description="O vendedor deve registrar pedidos sem conexão com a internet.",
                type=RequirementType.functional,
                status=RequirementStatus.draft,
                priority=RequirementPriority.high,
                author=bruno,
                actor="Vendedor externo",
                acceptance_criteria=(
                    "Sem conexão, o vendedor consegue criar, editar e salvar pedidos "
                    "localmente; os dados permanecem disponíveis após fechar e reabrir o app."
                ),
            ),
            Requirement(
                code="RF02",
                title="Sincronização ao reconectar",
                description="Pedidos offline são sincronizados automaticamente ao recuperar conexão.",
                type=RequirementType.functional,
                status=RequirementStatus.in_review,
                priority=RequirementPriority.high,
                author=bruno,
                actor="Vendedor externo",
                acceptance_criteria=(
                    "Ao recuperar a conexão, todos os pedidos pendentes são enviados ao "
                    "servidor; conflitos são sinalizados ao usuário sem perda de dados."
                ),
                dependencies="Depende de RF01 (cadastro de pedidos offline).",
            ),
            Requirement(
                code="RNF01",
                title="Suporte a Android 10 ou superior",
                description="O aplicativo deve suportar dispositivos com Android 10+.",
                type=RequirementType.non_functional,
                status=RequirementStatus.rejected,
                priority=RequirementPriority.low,
                author=ana,
                actor="Vendedor externo",
                acceptance_criteria=(
                    "O aplicativo instala e funciona corretamente em dispositivos com "
                    "Android 10 ou superior, validado em ao menos três modelos distintos."
                ),
            ),
        ]

        estoque = Project(
            name="Sistema de Gestão de Estoque",
            description="Sistema web para controle de entradas, saídas e níveis de estoque em tempo real.",
            status=ProjectStatus.active,
            manager="Bruno Analista",
            sponsor="Fernanda Souza (Diretora de Logística)",
            contact_email="fernanda.souza@cliente.com",
            contact_phone="+55 31 99876-1234",
            expected_start_date=date(2026, 2, 1),
            expected_end_date=date(2026, 8, 15),
            expected_savings=Decimal("310000.00"),
            estimated_costs=Decimal("175000.50"),
            problem=(
                "O controle de estoque é feito em planilhas descentralizadas, gerando "
                "divergências entre o estoque físico e o registrado e rupturas frequentes."
            ),
            objective=(
                "Centralizar o controle de estoque em um sistema único com atualização "
                "em tempo real, alertas de nível mínimo e rastreabilidade de movimentações."
            ),
            goals_metrics=(
                "Reduzir a divergência de inventário para menos de 2%; diminuir rupturas "
                "de estoque em 50% no primeiro semestre de uso."
            ),
            expected_deliverables=(
                "Sistema web de estoque, painel de indicadores, alertas automáticos e "
                "relatórios de movimentação."
            ),
        )
        estoque.memberships = [
            ProjectMembership(user=bruno, role=UserRole.admin),
            ProjectMembership(user=carla, role=UserRole.developer),
            ProjectMembership(user=daniel, role=UserRole.client),
        ]
        estoque.requirements = [
            Requirement(
                code="RF01",
                title="Registro de entradas e saídas de estoque",
                description="O operador deve registrar entradas e saídas de itens com quantidade e motivo.",
                type=RequirementType.functional,
                status=RequirementStatus.approved,
                priority=RequirementPriority.high,
                author=carla,
                actor="Operador de estoque",
                acceptance_criteria=(
                    "Cada movimentação registra item, quantidade, motivo, data/hora e "
                    "responsável; o saldo do item é atualizado imediatamente após a confirmação."
                ),
            ),
            Requirement(
                code="RF02",
                title="Alerta de nível mínimo de estoque",
                description="O sistema deve notificar quando um item atingir o nível mínimo configurado.",
                type=RequirementType.functional,
                status=RequirementStatus.in_review,
                priority=RequirementPriority.medium,
                author=carla,
                actor="Gestor de logística",
                acceptance_criteria=(
                    "Quando o saldo de um item atinge ou fica abaixo do nível mínimo, "
                    "o gestor recebe uma notificação no painel e por e-mail."
                ),
                business_rules=(
                    "O nível mínimo é configurável por item; itens sem nível mínimo "
                    "definido não disparam alertas."
                ),
                dependencies="Depende de RF01 (registro de movimentações).",
            ),
            Requirement(
                code="RNF01",
                title="Disponibilidade de 99,5%",
                description="O sistema deve estar disponível 99,5% do tempo em horário comercial.",
                type=RequirementType.non_functional,
                status=RequirementStatus.draft,
                priority=RequirementPriority.medium,
                author=carla,
                actor="Operador de estoque",
                acceptance_criteria=(
                    "A disponibilidade medida em horário comercial ao longo do mês é de "
                    "no mínimo 99,5%, comprovada por relatório de monitoramento."
                ),
            ),
        ]

        company.projects = [portal, mobile, estoque]

        session.add(company)
        session.commit()

        counts = {
            "companies": session.scalar(select(func.count()).select_from(Company)),
            "users": session.scalar(select(func.count()).select_from(User)),
            "projects": session.scalar(select(func.count()).select_from(Project)),
            "memberships": session.scalar(select(func.count()).select_from(ProjectMembership)),
            "requirements": session.scalar(select(func.count()).select_from(Requirement)),
        }
        print("Seed complete:")
        for label, n in counts.items():
            print(f"  {label:>13}: {n}")
        print(f"\nDev login password for all users: {DEV_PASSWORD!r}")
        print("Sample users: ana@labware.dev (admin), bruno@labware.dev (analyst),")
        print("              carla@labware.dev (developer), daniel@cliente.com (client)")
    finally:
        session.close()


if __name__ == "__main__":
    seed()
