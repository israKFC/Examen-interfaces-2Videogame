// ========================
// CONFIGURACIÓN JOYSTICK
// ========================
const int VRX = A0;   // eje X
const int VRY = A1;   // eje Y (no lo usamos, pero lo mandamos por si lo ocupas después)
const int SW  = 2;    // botón del joystick

void setup() {
  Serial.begin(9600);
  pinMode(SW, INPUT_PULLUP); // botón con resistencia pull-up interna
}

void loop() {
  int xVal = analogRead(VRX);   // 0 - 1023
  int yVal = analogRead(VRY);   // 0 - 1023
  int boton = digitalRead(SW);  // 1 = suelto, 0 = presionado

  // Enviar en formato: x,y,boton
  Serial.print(xVal);
  Serial.print(",");
  Serial.print(yVal);
  Serial.print(",");
  Serial.println(boton);

  delay(50); // un poco de tiempo para que no sature el puerto
}