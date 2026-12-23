import shutil

print("enable_ocr default  : True (check your constructor call)")
print("tesseract on PATH   :", shutil.which("tesseract"))      # None => problem 2

try:
    import pytesseract
    print("pytesseract         : OK")
except ImportError as e:
    print("pytesseract         : MISSING ->", e)               # problem 3

try:
    from PIL import Image
    print("Pillow              : OK")
except ImportError as e:
    print("Pillow              : MISSING ->", e)               # problem 4