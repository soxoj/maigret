import zipfile
from xml.dom import minidom

from maigret.report import save_xmind_report
from maigret.result import MaigretCheckResult, MaigretCheckStatus


def test_control_characters_in_profile_data_keep_the_xmind_file_readable(tmp_path):
    status = MaigretCheckResult(
        'u',
        'Site',
        'https://s/u',
        MaigretCheckStatus.CLAIMED,
        ids_data={'bio': 'hi\x0bthere\x00x', 'fullname': 'A\x1fB'},
        tags=['blog'],
    )
    results = {
        'Site': {'status': status, 'url_user': 'https://s/u', 'is_similar': False}
    }
    path = tmp_path / 'report.xmind'
    save_xmind_report(str(path), 'u', results)

    with zipfile.ZipFile(path) as archive:
        content = archive.read('content.xml')
    document = minidom.parseString(content)
    titles = [n.firstChild.data for n in document.getElementsByTagName('title') if n.firstChild]
    assert 'bio: hithere' + 'x' in titles
    assert 'fullname: AB' in titles
