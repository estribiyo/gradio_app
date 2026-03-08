import httpx
import logging

from .config import TESTS_API_BASE_URL, get_verify_ssl

logger = logging.getLogger(__name__)


async def auth(email, password):
    async with httpx.AsyncClient(verify=get_verify_ssl()) as client:
        response = await client.post(
            f"{TESTS_API_BASE_URL}/api/v1/login",
            json={"email": email, "password": password},
        )
        if response.status_code == 200:
            response.raise_for_status()
            return response.json()["token"]
        else:
            return None


async def import_questions_from_csv(archivo, access_token) -> bool:
    try:
        async with httpx.AsyncClient(verify=get_verify_ssl()) as client:
            response = await client.post(
                f"{TESTS_API_BASE_URL}/api/v1/questions/upload",
                files={"fileupload": open(archivo, "rb")},
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if response.status_code == 200:
                response.raise_for_status()
                logger.info(response.text)
                return True
            else:
                return False
    except Exception as e:
        logger.error(f"{e}")
        return False
