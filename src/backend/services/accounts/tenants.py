from sqlalchemy.orm import Session as DBSession

from backend.database.models import Tenant

# Every adult who signs up on this website belongs to one internal account. It is not a customer and it never
# holds a usable API key: the stored value is not the hash of any key, so no request can match it.
PLATFORM_TENANT_KEY_HASH = "platform-direct-users"
PLATFORM_TENANT_NAME = "گفتاریار"


def platform_tenant(db: DBSession) -> Tenant:
    # The internal account of the website itself. It is created once, on the first sign-up.
    tenant = db.query(Tenant).filter(Tenant.api_key_hash == PLATFORM_TENANT_KEY_HASH).first()
    if tenant is None:
        tenant = Tenant(
            name=PLATFORM_TENANT_NAME,
            api_key_hash=PLATFORM_TENANT_KEY_HASH,
            status="active",
            kind="platform",
        )
        db.add(tenant)
        db.commit()
        db.refresh(tenant)
    return tenant


def is_platform(tenant: Tenant | None) -> bool:
    return tenant is not None and tenant.kind == "platform"

