# youtubedl-android: Jackson mapuje odpowiedzi yt-dlp na klasy przez refleksję
-keep class com.yausername.** { *; }
-keep class com.fasterxml.jackson.** { *; }
-keepattributes *Annotation*, Signature, InnerClasses, EnclosingMethod
-dontwarn com.fasterxml.jackson.databind.**
-dontwarn java.beans.**
-dontwarn org.w3c.dom.bootstrap.**

# Skaner QR (ML Kit w usługach Google Play): moduły rejestrują się przez refleksję –
# bez tych reguł R8 usuwa ich konstruktory i aplikacja pada po naciśnięciu „Zeskanuj kod QR”
-keep class * implements com.google.firebase.components.ComponentRegistrar { <init>(); }
-keep class com.google.mlkit.**.*Registrar { <init>(); }

# Rozpakowanie Pythona/yt-dlp (youtubedl-android używa commons-compress, który tworzy klasy pól ZIP przez refleksję)
-keep class org.apache.commons.compress.** { *; }
-dontwarn org.apache.commons.compress.**
