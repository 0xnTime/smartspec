import enum


class CompanyStatus(enum.Enum):
    active = "active"
    blocked = "blocked"


class UserRole(enum.Enum):
    admin = "admin"
    analyst = "analyst"
    developer = "developer"
    client = "client"


class ProjectStatus(enum.Enum):
    active = "active"
    archived = "archived"


class RequirementType(enum.Enum):
    functional = "functional"
    non_functional = "non_functional"
    business_rule = "business_rule"

REQUIREMENT_CODE_PREFIXES = {
    RequirementType.functional: "RF",
    RequirementType.non_functional: "RNF",
    RequirementType.business_rule: "RB",
}


class RequirementStatus(enum.Enum):
    draft = "draft"
    in_review = "in_review"
    approved = "approved"
    rejected = "rejected"
    changes_requested = "changes_requested"


class RequirementPriority(enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"


class AuditAction(enum.Enum):
    """The kind of mutation an AuditLog row records (RF03 traceability)."""

    created = "created"
    updated = "updated"
    status_changed = "status_changed"
    deleted = "deleted"
