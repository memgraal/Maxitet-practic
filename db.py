from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    Text,
    ForeignKey,
    BLOB,
    TIMESTAMP,
    Identity,
)  
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import datetime
from sqlalchemy import UniqueConstraint
from sqlalchemy.exc import IntegrityError


Base = declarative_base()


# Пользователи 
class User(Base):
    __tablename__ = "users"  

    id = Column(Integer, Identity(), primary_key=True) 
    username = Column(Text, nullable=False)
    daily_photos_sent = Column(Integer, default=0)


# для фотографий в целом
class Photo(Base):
    __tablename__ = "photos" 

    id = Column(Integer, Identity(), primary_key=True)
    username = Column(Integer, ForeignKey("users.username"), nullable=False)
    file_path_telegram_id = Column(Text)  # Путь к изображению (его id в телеграм боте - я так решил хехе)
    file = Column(BLOB)  # Бинарное изображение
    embedding = Column(BLOB)  # Векторное представление лица
    emotion = Column(Text)  # Эмоция на фото
    created_at = Column(TIMESTAMP, default=datetime.datetime.now(datetime.timezone.utc))


# для отправленных фотографий (только не понял зачем... Но в тз указано - значит клипу)
class SentMatch(Base):
    __tablename__ = "sent_matches"  
    sender_id = Column(Integer, ForeignKey("users.id"), nullable=False, primary_key=True)  
    receiver_id = Column(Integer, ForeignKey("users.id"), nullable=False, primary_key=True) 
    photo_id = Column(Integer, ForeignKey("photos.id"), nullable=False)
    created_at = Column(TIMESTAMP, default=datetime.datetime.now(datetime.timezone.utc))

    __table_args__ = (UniqueConstraint('sender_id', 'receiver_id', 'photo_id'),)  


# Создание 🤥
def create_database(db_url="sqlite:///facial_data.db"):
    engine = create_engine(db_url)
    Base.metadata.create_all(engine)


# Создание сессии 🥴
def get_session(db_url="sqlite:///facial_data.db"):
    engine = create_engine(db_url)
    Session = sessionmaker(bind=engine)
    return Session()


def fill_matches(session, sender_id, receiver_id, photo_id):
    
    try:
        match = SentMatch(
            sender_id=sender_id,
            receiver_id=receiver_id,
            photo_id=photo_id
        )
        session.add(match)
        session.commit()
        print("✅ Совпадение успешно добавлено в таблицу sent_matches.")
        return True

    except IntegrityError:
        session.rollback()
        print("⚠️ Такая запись уже существует в sent_matches (уникальное ограничение).")
        return False

    except Exception as e:
        session.rollback()
        print(f"🚨 Ошибка при добавлении записи в sent_matches: {e}")
        return False


if __name__ == "__main__":  
    create_database()  
