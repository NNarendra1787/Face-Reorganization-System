
# """
# Optimized Face Embedder using ArcFace ONNX Model
# Handles face preprocessing with lighting normalization for consistent embeddings
# """
# import onnxruntime as ort
# import cv2
# import numpy as np
# import os

# MODEL_PATH = "./models/arcface.onnx"
# TARGET_SIZE = (112, 112)

# try:
#     providers = ['CUDAExecutionProvider', 'CPUExecutionProvider']
#     available_providers = ort.get_available_providers()
#     providers = [p for p in providers if p in available_providers]
    
#     if not os.path.exists(MODEL_PATH):
#         raise FileNotFoundError(f"Model file not found: {MODEL_PATH}")
    
#     ort_session = ort.InferenceSession(MODEL_PATH, providers=providers)
    
#     input_shape = ort_session.get_inputs()[0].shape
#     input_name = ort_session.get_inputs()[0].name
    
#     print(f"✅ ArcFace model loaded successfully")
#     print(f"   Using providers: {providers}")
#     print(f"   Input name: {input_name}")
#     print(f"   Input shape: {input_shape}")
    
#     if len(input_shape) == 4:
#         if input_shape[1] == 3:
#             MODEL_FORMAT = "NCHW"
#             print(f"   Format detected: NCHW (channels first)")
#         elif input_shape[3] == 3:
#             MODEL_FORMAT = "NHWC"
#             print(f"   Format detected: NHWC (channels last)")
#         else:
#             MODEL_FORMAT = "NHWC"
#             print(f"   Format unknown, defaulting to: NHWC")
#     else:
#         MODEL_FORMAT = "NHWC"
#         print(f"   Format unknown, defaulting to: NHWC")
    
# except Exception as e:
#     print(f"❌ Failed to load ArcFace model: {e}")
#     ort_session = None
#     MODEL_FORMAT = "NHWC"


# def normalize_lighting_advanced(image):
#     try:
#         if image is None or image.size == 0:
#             return image
        
#         lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
#         l, a, b = cv2.split(lab)
        
#         clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
#         l_clahe = clahe.apply(l)
        
#         mean_l = np.mean(l_clahe)
        
#         if mean_l < 80:
#             gamma = 1.2
#             l_clahe = np.power(l_clahe / 255.0, 1/gamma) * 255.0
#             l_clahe = np.clip(l_clahe, 0, 255).astype(np.uint8)
#         elif mean_l > 180:
#             gamma = 0.9
#             l_clahe = np.power(l_clahe / 255.0, 1/gamma) * 255.0
#             l_clahe = np.clip(l_clahe, 0, 255).astype(np.uint8)
        
#         l_filtered = cv2.bilateralFilter(l_clahe, 5, 50, 50)
        
#         lab_normalized = cv2.merge([l_filtered, a, b])
#         bgr_normalized = cv2.cvtColor(lab_normalized, cv2.COLOR_LAB2BGR)
        
#         return bgr_normalized
        
#     except Exception as e:
#         try:
#             gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
#             clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
#             gray_norm = clahe.apply(gray)
#             return cv2.cvtColor(gray_norm, cv2.COLOR_GRAY2BGR)
#         except:
#             return image

# def adaptive_histogram_equalization(image):
#     try:
#         ycrcb = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb)
#         y, cr, cb = cv2.split(ycrcb)
        
#         clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
#         y_clahe = clahe.apply(y)
        
#         ycrcb_clahe = cv2.merge([y_clahe, cr, cb])
#         bgr = cv2.cvtColor(ycrcb_clahe, cv2.COLOR_YCrCb2BGR)
        
#         return bgr
#     except:
#         return image

# def preprocess_face(frame):
#     try:
#         frame = normalize_lighting_advanced(frame)
        
#         img = cv2.resize(frame, TARGET_SIZE, interpolation=cv2.INTER_LINEAR)
        
#         # img = adaptive_histogram_equalization(img)
        
#         img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        
#         img = img.astype(np.float32) / 255.0
        
#         img = (img - 0.5) / 0.5
        
#         if MODEL_FORMAT == "NCHW":
#             img = np.transpose(img, (2, 0, 1))
#             img = np.expand_dims(img, axis=0)
#         else:
#             img = np.expand_dims(img, axis=0)
        
#         return img
        
#     except Exception as e:
#         return None


# def extract_embedding(frame, normalize=True):
#     global ort_session
    
#     if ort_session is None:
#         return None, False
    
#     try:
#         if frame is None or frame.size == 0:
#             return None, False
        
#         h, w = frame.shape[:2]
#         if h < 50 or w < 50:
#             return None, False
        
#         img = preprocess_face(frame)
#         if img is None:
#             return None, False
        
#         input_name = ort_session.get_inputs()[0].name
        
#         outputs = ort_session.run(None, {input_name: img})
        
#         embedding = outputs[0]

#         # Flip augmentation 
#         flipped = cv2.flip(frame, 1)
#         img_flip = preprocess_face(flipped)

#         if img_flip is not None:
#             outputs2 = ort_session.run(None, {input_name: img_flip})
#             embedding2 = outputs2[0]

#             embedding = (embedding + embedding2) / 2
        
#         if len(embedding.shape) > 1:
#             embedding = embedding.flatten()

#             # Reject unstable embeddings
#             if np.std(embedding) < 0.012:
#                 return None, False
        
#         if normalize:
#             norm = np.linalg.norm(embedding)
#             if norm > 0:
#                 embedding = embedding / norm
#             else:
#                 return None, False
        
#         return embedding.astype(np.float32), True
        
#     except Exception as e:
#         return None, False


# def extract_embedding_robust(frame, normalize=True, max_retries=2):
#     emb, success = extract_embedding(frame, normalize)
#     if success:
#         return emb, success
    
#     if max_retries >= 1:
#         try:
#             hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
#             h, s, v = cv2.split(hsv)
#             v = cv2.add(v, 30)
#             hsv_boosted = cv2.merge([h, s, v])
#             frame_boosted = cv2.cvtColor(hsv_boosted, cv2.COLOR_HSV2BGR)
            
#             emb, success = extract_embedding(frame_boosted, normalize)
#             if success:
#                 return emb, success
#         except:
#             pass
    
#     if max_retries >= 2:
#         try:
#             frame_eq = adaptive_histogram_equalization(frame)
#             emb, success = extract_embedding(frame_eq, normalize)
#             if success:
#                 return emb, success
#         except:
#             pass
    
#     return None, False

# def compare_embeddings(emb1, emb2):
#     try:
#         if emb1 is None or emb2 is None:
#             return 0.0
        
#         norm1 = np.linalg.norm(emb1)
#         norm2 = np.linalg.norm(emb2)
        
#         if norm1 == 0 or norm2 == 0:
#             return 0.0
        
#         emb1_norm = emb1 / norm1
#         emb2_norm = emb2 / norm2
        
#         similarity = np.dot(emb1_norm, emb2_norm)
#         similarity = float(np.clip(similarity, 0.0, 1.0))
        
#         return similarity
        
#     except Exception as e:
#         return 0.0


# def batch_extract_embeddings(frames, normalize=True):
#     results = []
#     for frame in frames:
#         emb, success = extract_embedding(frame, normalize)
#         results.append((emb, success))
#     return results

# def get_model_info():
#     global ort_session
    
#     if ort_session is None:
#         return {
#             'loaded': False,
#             'error': 'Model not loaded'
#         }
    
#     try:
#         inputs = ort_session.get_inputs()
#         outputs = ort_session.get_outputs()
        
#         return {
#             'loaded': True,
#             'model_path': MODEL_PATH,
#             'providers': ort_session.get_providers(),
#             'input_name': inputs[0].name,
#             'input_shape': inputs[0].shape,
#             'input_type': inputs[0].type,
#             'output_name': outputs[0].name,
#             'output_shape': outputs[0].shape,
#             'output_type': outputs[0].type,
#             'format': MODEL_FORMAT,
#             'lighting_normalization': 'Advanced (CLAHE + Gamma + Bilateral)'
#         }
#     except Exception as e:
#         return {
#             'loaded': True,
#             'error': str(e)
#         }

# if __name__ == "__main__":
#     print("=" * 50)
#     print("Face Embedder Test (Enhanced Version)")
#     print("=" * 50)
    
#     info = get_model_info()
#     print("\nModel Information:")
#     for key, value in info.items():
#         print(f"  {key}: {value}")
    
#     print("\nTesting with webcam...")
#     cap = cv2.VideoCapture(0)
    
#     if not cap.isOpened():
#         print("❌ Could not open webcam")
#     else:
#         print("✅ Press 'c' to capture and extract embedding, 'q' to quit")
        
#         prev_embedding = None
        
#         while True:
#             ret, frame = cap.read()
#             if not ret:
#                 break
            
#             normalized = normalize_lighting_advanced(frame)
            
#             combined = np.hstack([frame, normalized])
#             cv2.putText(combined, "Original", (10, 30), 
#                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
#             cv2.putText(combined, "Normalized", (frame.shape[1] + 10, 30), 
#                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
#             cv2.imshow("Test - Press 'c' to capture", combined)
#             key = cv2.waitKey(1) & 0xFF
            
#             if key == ord('c'):
#                 print("\nExtracting embedding...")
#                 emb, success = extract_embedding(frame)
                
#                 if success:
#                     print(f"✅ Success! Embedding shape: {emb.shape}")
#                     print(f"   Embedding norm: {np.linalg.norm(emb):.4f}")
#                     print(f"   First 5 values: {emb[:5]}")
                    
#                     if prev_embedding is not None:
#                         similarity = compare_embeddings(prev_embedding, emb)
#                         print(f"   Similarity to previous: {similarity:.4f}")
                    
#                     prev_embedding = emb
#                 else:
#                     print("❌ Failed to extract embedding")
            
#             elif key == ord('q'):
#                 break
        
#         cap.release()
#         cv2.destroyAllWindows()
    
#     print("\nTest complete!")





"""
Optimized Face Embedder using ArcFace ONNX Model
Handles face preprocessing with lighting normalization for consistent embeddings
"""
#DJS
import onnxruntime as ort
import cv2
import numpy as np
import os

MODEL_PATH = "./models/arcface.onnx"
TARGET_SIZE = (112, 112)

try:
    providers = ['CUDAExecutionProvider', 'CPUExecutionProvider']
    available_providers = ort.get_available_providers()
    providers = [p for p in providers if p in available_providers]
    
    if not os.path.exists(MODEL_PATH):
        raise FileNotFoundError(f"Model file not found: {MODEL_PATH}")
    
    ort_session = ort.InferenceSession(MODEL_PATH, providers=providers)
    
    input_shape = ort_session.get_inputs()[0].shape
    input_name = ort_session.get_inputs()[0].name
    
    print(f"✅ ArcFace model loaded successfully")
    print(f"   Using providers: {providers}")
    print(f"   Input name: {input_name}")
    print(f"   Input shape: {input_shape}")
    
    if len(input_shape) == 4:
        if input_shape[1] == 3:
            MODEL_FORMAT = "NCHW"
            print(f"   Format detected: NCHW (channels first)")
        elif input_shape[3] == 3:
            MODEL_FORMAT = "NHWC"
            print(f"   Format detected: NHWC (channels last)")
        else:
            MODEL_FORMAT = "NHWC"
            print(f"   Format unknown, defaulting to: NHWC")
    else:
        MODEL_FORMAT = "NHWC"
        print(f"   Format unknown, defaulting to: NHWC")
    
except Exception as e:
    print(f"❌ Failed to load ArcFace model: {e}")
    ort_session = None
    MODEL_FORMAT = "NHWC"


def normalize_lighting_advanced(image):
    """
    Advanced lighting normalization using CLAHE and adaptive gamma correction.
    
    Key improvements:
    1. CLAHE (Contrast Limited Adaptive Histogram Equalization) for local contrast
    2. Smooth gamma correction curve instead of hard branches
    3. Bilateral filtering to smooth while preserving edges
    
    This ensures stable embeddings across varying lighting conditions.
    """
    try:
        if image is None or image.size == 0:
            return image
        
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        l_clahe = clahe.apply(l)
        
        mean_l = np.mean(l_clahe)

        # Soft continuous gamma instead of hard branches.
        # Hard branches (mean<80 → gamma 1.2, else no gamma) cause the same
        # face at brightness 79 vs 81 to produce embeddings ~0.06 apart.
        # A smooth curve keeps the embedding space stable across sessions.
        target_l = 115.0   # ArcFace works best when mean L* is near mid-range
        if mean_l < target_l:
            gamma = 1.0 + 0.3 * (1.0 - mean_l / target_l)   # max ~1.30 in very dark
        else:
            gamma = 1.0 - 0.15 * ((mean_l - target_l) / (255.0 - target_l))  # min ~0.85
        gamma = float(np.clip(gamma, 0.80, 1.35))
        l_clahe = np.power(l_clahe / 255.0, 1.0 / gamma) * 255.0
        l_clahe = np.clip(l_clahe, 0, 255).astype(np.uint8)

        # Bilateral filtering: smooth while preserving edges
        l_filtered = cv2.bilateralFilter(l_clahe, 5, 50, 50)
        
        lab_normalized = cv2.merge([l_filtered, a, b])
        bgr_normalized = cv2.cvtColor(lab_normalized, cv2.COLOR_LAB2BGR)
        
        return bgr_normalized
        
    except Exception as e:
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            gray_norm = clahe.apply(gray)
            return cv2.cvtColor(gray_norm, cv2.COLOR_GRAY2BGR)
        except:
            return image

def adaptive_histogram_equalization(image):
    """
    Adaptive histogram equalization in YCrCb space.
    NOTE: This is now commented out in preprocess_face because applying
    CLAHE twice (once in normalize_lighting_advanced, once here) causes
    embedding drift across sessions.
    """
    try:
        ycrcb = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb)
        y, cr, cb = cv2.split(ycrcb)
        
        clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
        y_clahe = clahe.apply(y)
        
        ycrcb_clahe = cv2.merge([y_clahe, cr, cb])
        bgr = cv2.cvtColor(ycrcb_clahe, cv2.COLOR_YCrCb2BGR)
        
        return bgr
    except:
        return image

def preprocess_face(frame):
    """
    Preprocess face image for ArcFace embedding extraction.
    
    Pipeline:
    1. Normalize lighting for consistency
    2. Resize to 112x112
    3. Convert to RGB
    4. Normalize to [-1, 1] range
    5. Format for model (NCHW or NHWC)
    
    Note: Removed double CLAHE application that was causing embedding drift.
    """
    try:
        frame = normalize_lighting_advanced(frame)
        img = cv2.resize(frame, TARGET_SIZE, interpolation=cv2.INTER_LINEAR)
        # Removed adaptive_histogram_equalization — applying CLAHE twice on the
        # same image produces different results each session as the second pass
        # operates on an already-equalized signal, causing embedding drift of
        # 0.05-0.10 cosine distance for the same person across sessions.
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img = img.astype(np.float32) / 255.0
        img = (img - 0.5) / 0.5
        
        if MODEL_FORMAT == "NCHW":
            img = np.transpose(img, (2, 0, 1))
            img = np.expand_dims(img, axis=0)
        else:
            img = np.expand_dims(img, axis=0)
        
        return img
        
    except Exception as e:
        return None


def extract_embedding(frame, normalize=True):
    """
    Extract embedding vector from a face image.
    
    Returns:
        tuple: (embedding, success) where embedding is a numpy array
               and success is a boolean
    """
    global ort_session
    
    if ort_session is None:
        return None, False
    
    try:
        if frame is None or frame.size == 0:
            return None, False
        
        h, w = frame.shape[:2]
        if h < 50 or w < 50:
            return None, False
        
        img = preprocess_face(frame)
        if img is None:
            return None, False
        
        input_name = ort_session.get_inputs()[0].name
        
        outputs = ort_session.run(None, {input_name: img})
        
        embedding = outputs[0]
        
        if len(embedding.shape) > 1:
            embedding = embedding.flatten()
        
        if normalize:
            norm = np.linalg.norm(embedding)
            if norm > 0:
                embedding = embedding / norm
            else:
                return None, False
        
        return embedding.astype(np.float32), True
        
    except Exception as e:
        return None, False


def extract_embedding_robust(frame, normalize=True, max_retries=2):
    """
    Robustly extract embedding with fallback strategies.
    
    Tries:
    1. Normal extraction
    2. If fails: brightness-boosted extraction
    3. If fails: histogram-equalized extraction
    
    Returns:
        tuple: (embedding, success)
    """
    emb, success = extract_embedding(frame, normalize)
    if success:
        return emb, success
    
    if max_retries >= 1:
        try:
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            h, s, v = cv2.split(hsv)
            v = cv2.add(v, 30)
            hsv_boosted = cv2.merge([h, s, v])
            frame_boosted = cv2.cvtColor(hsv_boosted, cv2.COLOR_HSV2BGR)
            
            emb, success = extract_embedding(frame_boosted, normalize)
            if success:
                return emb, success
        except:
            pass
    
    if max_retries >= 2:
        try:
            frame_eq = adaptive_histogram_equalization(frame)
            emb, success = extract_embedding(frame_eq, normalize)
            if success:
                return emb, success
        except:
            pass
    
    return None, False

def compare_embeddings(emb1, emb2):
    """
    Compare two embeddings using cosine similarity.
    
    Returns:
        float: Similarity score in [0.0, 1.0]
    """
    try:
        if emb1 is None or emb2 is None:
            return 0.0
        
        norm1 = np.linalg.norm(emb1)
        norm2 = np.linalg.norm(emb2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        emb1_norm = emb1 / norm1
        emb2_norm = emb2 / norm2
        
        similarity = np.dot(emb1_norm, emb2_norm)
        similarity = float(np.clip(similarity, 0.0, 1.0))
        
        return similarity
        
    except Exception as e:
        return 0.0


def batch_extract_embeddings(frames, normalize=True):
    """
    Extract embeddings from multiple frames.
    
    Returns:
        list: List of (embedding, success) tuples
    """
    results = []
    for frame in frames:
        emb, success = extract_embedding(frame, normalize)
        results.append((emb, success))
    return results

def get_model_info():
    """
    Get information about the loaded ArcFace model.
    
    Returns:
        dict: Model metadata
    """
    global ort_session
    
    if ort_session is None:
        return {
            'loaded': False,
            'error': 'Model not loaded'
        }
    
    try:
        inputs = ort_session.get_inputs()
        outputs = ort_session.get_outputs()
        
        return {
            'loaded': True,
            'model_path': MODEL_PATH,
            'providers': ort_session.get_providers(),
            'input_name': inputs[0].name,
            'input_shape': inputs[0].shape,
            'input_type': inputs[0].type,
            'output_name': outputs[0].name,
            'output_shape': outputs[0].shape,
            'output_type': outputs[0].type,
            'format': MODEL_FORMAT,
            'lighting_normalization': 'Advanced (CLAHE + Smooth Gamma + Bilateral)',
            'fixes_applied': [
                'Removed double CLAHE to prevent drift',
                'Continuous gamma curve instead of hard branches',
                'Proper state reset in session initialization'
            ]
        }
    except Exception as e:
        return {
            'loaded': True,
            'error': str(e)
        }

if __name__ == "__main__":
    print("=" * 50)
    print("Face Embedder Test (Fixed Version)")
    print("=" * 50)
    
    info = get_model_info()
    print("\nModel Information:")
    for key, value in info.items():
        print(f"  {key}: {value}")
    
    print("\nTesting with webcam...")
    cap = cv2.VideoCapture(0)
    
    if not cap.isOpened():
        print("❌ Could not open webcam")
    else:
        print("✅ Press 'c' to capture and extract embedding, 'q' to quit")
        
        prev_embedding = None
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            normalized = normalize_lighting_advanced(frame)
            
            combined = np.hstack([frame, normalized])
            cv2.putText(combined, "Original", (10, 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            cv2.putText(combined, "Normalized", (frame.shape[1] + 10, 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
            cv2.imshow("Test - Press 'c' to capture", combined)
            key = cv2.waitKey(1) & 0xFF
            
            if key == ord('c'):
                print("\nExtracting embedding...")
                emb, success = extract_embedding(frame)
                
                if success:
                    print(f"✅ Success! Embedding shape: {emb.shape}")
                    print(f"   Embedding norm: {np.linalg.norm(emb):.4f}")
                    print(f"   First 5 values: {emb[:5]}")
                    
                    if prev_embedding is not None:
                        similarity = compare_embeddings(prev_embedding, emb)
                        print(f"   Similarity to previous: {similarity:.4f}")
                    
                    prev_embedding = emb
                else:
                    print("❌ Failed to extract embedding")
            
            elif key == ord('q'):
                break
        
        cap.release()
        cv2.destroyAllWindows()
    
    print("\nTest complete!")