import { orDash } from "../lib/format.js";

export const PROJECT_STATUS_LABELS = {
  active: "Ativo",
  archived: "Arquivado",
};

export const REQUIREMENT_TYPE_LABELS = {
  functional: "Funcional",
  non_functional: "Não funcional",
  business_rule: "Regra de negócio",
};

export const REQUIREMENT_PRIORITY_LABELS = {
  low: "Baixa",
  medium: "Média",
  high: "Alta",
};

export const REQUIREMENT_STATUS_LABELS = {
  draft: "Rascunho",
  in_review: "Em revisão",
  approved: "Aprovado",
  rejected: "Rejeitado",
  changes_requested: "Mudanças solicitadas",
};

export const MEMBER_ROLE_LABELS = {
  admin: "Administrador",
  analyst: "Analista",
  developer: "Desenvolvedor",
  client: "Cliente",
};

export function projectStatusLabel(value) {
  return PROJECT_STATUS_LABELS[value] || orDash(value);
}

export function memberRoleLabel(value) {
  return MEMBER_ROLE_LABELS[value] || orDash(value);
}

export function requirementTypeLabel(value) {
  return REQUIREMENT_TYPE_LABELS[value] || value;
}

export function requirementPriorityLabel(value) {
  return REQUIREMENT_PRIORITY_LABELS[value] || value;
}

export function requirementStatusLabel(value) {
  return REQUIREMENT_STATUS_LABELS[value] || value;
}
