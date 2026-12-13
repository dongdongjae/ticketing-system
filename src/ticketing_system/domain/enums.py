from enum import StrEnum


class SeatGrade(StrEnum):
    VIP = "VIP"
    R = "R"
    S = "S"


class PerformanceStatus(StrEnum):
    DRAFT = "DRAFT"
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"
    FINISHED = "FINISHED"


class PerformanceSeatStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    SOLD = "SOLD"


class UserRole(StrEnum):
    USER = "USER"
    ADMIN = "ADMIN"


class ReservationStatus(StrEnum):
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"
