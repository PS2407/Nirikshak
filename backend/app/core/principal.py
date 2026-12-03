"""The logged-in user together with the scopes of every role they hold."""

from dataclasses import dataclass, field

from app.models import Role, User

# Used to pick the "main" role shown in the interface when a user holds several.
ROLE_PRIORITY = [Role.OWNER, Role.DIRECTOR, Role.MODULE_LEAD, Role.FACULTY, Role.STUDENT]


@dataclass
class Principal:
    user: User
    is_owner: bool = False
    director_centres: set[int] = field(default_factory=set)
    lead_scopes: set[tuple[int, int]] = field(default_factory=set)  # (centre_id, course_id)
    faculty_centres: set[int] = field(default_factory=set)
    student_centres: set[int] = field(default_factory=set)

    @classmethod
    def from_user(cls, user: User) -> "Principal":
        p = cls(user=user)
        for ra in user.roles:
            if ra.role == Role.OWNER:
                p.is_owner = True
            elif ra.role == Role.DIRECTOR and ra.centre_id is not None:
                p.director_centres.add(ra.centre_id)
            elif ra.role == Role.MODULE_LEAD and ra.centre_id is not None and ra.course_id is not None:
                p.lead_scopes.add((ra.centre_id, ra.course_id))
            elif ra.role == Role.FACULTY and ra.centre_id is not None:
                p.faculty_centres.add(ra.centre_id)
            elif ra.role == Role.STUDENT and ra.centre_id is not None:
                p.student_centres.add(ra.centre_id)
        return p

    @property
    def role_set(self) -> set[Role]:
        return {ra.role for ra in self.user.roles}

    @property
    def primary_role(self) -> Role | None:
        roles = self.role_set
        return next((r for r in ROLE_PRIORITY if r in roles), None)

    @property
    def is_staff(self) -> bool:
        return self.is_owner or bool(self.director_centres or self.lead_scopes or self.faculty_centres)

    def leads(self, centre_id: int, course_id: int) -> bool:
        return (centre_id, course_id) in self.lead_scopes

    def directs(self, centre_id: int) -> bool:
        return centre_id in self.director_centres
