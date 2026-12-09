from io import BytesIO
from PIL import Image
from werkzeug.datastructures import FileStorage
from app.uploads import save_image, open_image
from app.extensions import db


def test_persistent_upload(app):
    app.config['UPLOAD_STORAGE'] = 'database'
    stream = BytesIO()
    Image.new('RGB', (32, 32)).save(stream, 'PNG')
    stream.seek(0)
    name = save_image(FileStorage(stream=stream, filename='photo.png'), 'evidence')
    db.session.commit()
    db.session.remove()
    assert open_image('reports', name) is None
    assert Image.open(open_image('evidence', name)).format == 'WEBP'


def test_mysql_blob_type():
    from sqlalchemy.dialects import mysql
    from app.models import StoredImage
    assert StoredImage.__table__.c.content.type.compile(dialect=mysql.dialect()) == 'MEDIUMBLOB'


def test_invalid_image(app):
    import pytest
    from werkzeug.exceptions import BadRequest
    with pytest.raises(BadRequest):
        save_image(FileStorage(stream=BytesIO(b'not an image'), filename='fake.png'))


def test_replacement_and_no_local_storage(app, tmp_path):
    from app.uploads import delete_database_image
    from app.models import StoredImage
    app.config.update(UPLOAD_STORAGE='database', UPLOAD_ROOT=str(tmp_path / 'unused'))
    def upload():
        stream = BytesIO()
        Image.new('RGB', (1400, 800)).save(stream, 'PNG')
        stream.seek(0)
        return save_image(FileStorage(stream=stream, filename='photo.png'))
    first = upload()
    db.session.commit()
    second = upload()
    delete_database_image('reports', first)
    db.session.commit()
    db.session.remove()
    assert db.session.get(StoredImage, first) is None
    assert max(Image.open(open_image('reports', second)).size) == 1200
    assert not (tmp_path / 'unused').exists()
