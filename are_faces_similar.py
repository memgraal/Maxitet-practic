from deepface import DeepFace

def are_faces_similar(image1_path, image2_path, threshold=0.2, similarity_threshold=0.5):
    try:
        print(f"[LOG] Проверка изображений: {image1_path} и {image2_path} с порогом: {threshold} и порогом схожести: {similarity_threshold}")

        # Сравниваем изображения
        result = DeepFace.verify(
            img1_path=image1_path,
            img2_path=image2_path,
            enforce_detection=False
        )
        
        # Логируем результат сравнения
        print(f"[DEBUG] DeepFace result: {result}")

        # Извлекаем расстояние и статус верификации
        distance = result.get("distance")
        verified = result.get("verified", False)

        if distance is None:
            print(f"[ERROR] Расстояние не найдено в результате.")
            return False

        # Логируем расстояние и статус верификации
        print(f"[DEBUG] Расстояние: {distance}, Верифицировано: {verified}")

        # Если расстояние меньше заданного порога схожести, считаем их похожими
        if distance < similarity_threshold:
            print("[INFO] Лица схожи по расстоянию.")
            return True

        # Если лица верифицированы и расстояние меньше порога
        if verified and distance < threshold:
            print("[INFO] Лица схожи и верифицированы.")
            return True
        else:
            print("[INFO] Лица не схожи.")
            return False

    except Exception as e:
        print(f"[ERROR] Ошибка при сравнении лиц: {e}")
        return False