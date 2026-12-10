"""Import all models so SQLAlchemy (and Alembic) know every table."""
from src.buses.models import Bus, RouteStop  # noqa: F401
from src.favorites.models import Favorite  # noqa: F401
from src.reports.models import Report  # noqa: F401
from src.search.models import SearchLog  # noqa: F401
from src.stops.models import Stop  # noqa: F401
from src.users.models import User  # noqa: F401