// عدد الصفوف والأعمدة بناءً على تصميم الكيبورد
const int numRows = 5;
const int numCols = 10;

// مصفوفة تمثل الأزرار بناءً على ترتيب الآلة الحاسبة Casio fx-991ES Plus
const char* keypad[numRows][numCols] = {
  {"0", "1", "4", "7", "RCL", "(-)", ".=", "calc", "shift", "alpha"},  // الصف 1
  {".", "2", "5", "8", "(", "Ing", ",", "√(", "∫", "<"},   // الصف 2
  {"*10", "3", "6", "9", ")", "sin", "hyp", "x2", "v", "^("},  // الصف 3
  {"Ans", "+", "×", "DEL", "SD", "cos", "log", "X?", ">", "mode"}, // الصف 4
  {"=", "-", "÷", "AC", "M+", "tan", "ln", "x", "x-1", "off"} // الصف 5
};

// تعيين دبابيس الصفوف والأعمدة
const int rowPins[numRows] = {A0, A1, A2, A3, A4}; // A0 إلى A4 للصفوف
const int colPins[numCols] = {2, 3, 4, 5, 6, 12, 8, 9, 10, 11}; // D2 إلى D11 للأعمدة

void setup() {
  // بدء التواصل التسلسلي مع ESP32
  Serial.begin(9600);

  // إعداد دبابيس الصفوف كمخارج وضبطها على HIGH
  for (int i = 0; i < numRows; i++) {
    pinMode(rowPins[i], OUTPUT);
    digitalWrite(rowPins[i], HIGH);
  }

  // إعداد دبابيس الأعمدة كمدخلات مع تفعيل المقاومة الداخلية للـ Pull-Up
  for (int i = 0; i < numCols; i++) {
    pinMode(colPins[i], INPUT_PULLUP);
  }
}

void loop() {
  // مسح كل صف على حدة
  for (int row = 0; row < numRows; row++) {
    // ضبط الصف الحالي على LOW
    digitalWrite(rowPins[row], LOW);

    // قراءة كل عمود للتحقق من الضغط
    for (int col = 0; col < numCols; col++) {
      if (digitalRead(colPins[col]) == LOW) { // إذا كان الزر مضغوطًا
        delay(50); // انتظار للتخلص من التشويش (Debounce)
        if (digitalRead(colPins[col]) == LOW) { // تأكيد الضغط
          // إرسال الرمز المرتبط بالزر مباشرة إلى ESP32
          Serial.println(keypad[row][col]);

          // الانتظار حتى يتم تحرير الزر لتجنب التكرار المستمر
          while (digitalRead(colPins[col]) == LOW);
          delay(50); // انتظار إضافي بعد تحرير الزر
        }
      }
    }

    // إعادة الصف إلى HIGH بعد المسح
    digitalWrite(rowPins[row], HIGH);
  }

  // انتظار قصير قبل إعادة المسح لتقليل تحميل المعالج
  delay(50);
}
