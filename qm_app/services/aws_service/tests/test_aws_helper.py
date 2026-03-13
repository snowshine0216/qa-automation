from pathlib import Path
import sys


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.services.aws_service.aws_helper import AWSHelperService


def test_upgrade_service():
    aws_service = AWSHelperService(
        env_id='364020',
        user='mstr',
        pwd=''
    )
    aws_service.upgrade_collaboration_with_latest_version(branch='m2021')


if __name__ == '__main__':
    test_upgrade_service()
