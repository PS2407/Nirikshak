from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"  # platform owner, full access
    DIRECTOR = "director"  # super admin of a centre
    MODULE_LEAD = "module_lead"  # admin of one course at a centre
    FACULTY = "faculty"  # teaches assigned modules
    STUDENT = "student"


class BatchMode(StrEnum):
    ONLINE = "online"
    OFFLINE = "offline"


class EnrollmentStatus(StrEnum):
    ACTIVE = "active"
    WITHDRAWN = "withdrawn"


STAFF_ROLES = {Role.DIRECTOR, Role.MODULE_LEAD, Role.FACULTY}
