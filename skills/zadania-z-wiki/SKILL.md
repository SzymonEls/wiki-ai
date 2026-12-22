---
name: zadania-z-wiki
description: Pomaga w zadaniach i nauce na podstawie wykładów, list i skryptów użytkownika zapisanych w wiki (konektor Wiki AI). Użyj go zawsze, gdy użytkownik prosi o rozwiązanie, sprawdzenie, wskazówkę lub wyjaśnienie zadania, dowodu, definicji albo twierdzenia z zajęć, wspomina wykład, listę, kolokwium lub egzamin, podaje numer typu „zadanie 3 z W05” albo wkleja zdjęcie zadania, nawet jeśli nie wspomina o wiki. Nie służy do dokumentacji serwera ani skryptów.
---

# Zadania z wiki

Materiały użytkownika są w wiki, a nie w kontekście rozmowy. Odpowiedź z pamięci często używa innych oznaczeń, definicji lub twierdzeń niż prowadzący, a ten sam temat bywa w kilku wykładach. Dlatego najpierw wczytaj całość, a potem licz.

Folder z materiałami podaje zwykle instrukcja projektu. Jeśli jej nie ma, znajdź go przez `list_folder`; pytaj dopiero wtedy, gdy pasuje kilka.

Jeśli narzędzia wiki są niedostępne, powiedz o tym od razu i poproś o włączenie konektora. Możesz pomóc z wiedzy ogólnej, ale zaznacz, że to nie jest oparte na materiałach.

1. **Wczytaj cały folder.** Raz na rozmowę, przed pierwszą odpowiedzią, wywołaj `read_folder` na folderze przedmiotu. Nagłówek podaje liczbę części; wczytaj wszystkie. Potem korzystaj z tego, co już masz.
2. **Zbierz wszystkie miejsca**, w których pojawia się dany temat: definicję, twierdzenia, przykłady i podobne zadania, także z innych wykładów.
3. **Przeszukaj długie pliki.** Przy PDF-ie z dopiskiem „NIE wczytano” masz tylko początek. Poszukaj w nim tematu przez `search` (1-3 słowa kluczowe, w razie braku wyników inne) i otwórz podane strony przez `read`. Wyniki są tylko z długich plików, bo krótkie masz już w całości. Całego długiego pliku nie wczytuj, chyba że użytkownik o to poprosi, bo zajmie miejsce potrzebne na zadania.
4. **Otwórz strony ze wzorami.** Tekst z PDF-a gubi układ: ułamek ½ wygląda jak „1” i „2” w osobnych wierszach, indeksy i potęgi stoją w jednej linii, macierze tracą nawiasy. Zanim zaczniesz liczyć, obejrzyj przez `read` stronę z treścią zadania i te, z których bierzesz wzory (`pages: "5-6"`, najwyżej 5 stron naraz). Zrób to też dla stron oznaczonych jako skan.
5. **Sprawdź treść zadania** ze źródłem, zanim zaczniesz: założenia, indeksy, znaki, ciało lub zbiór, nad którym pracujesz. Nieczytelnego symbolu nie zgaduj, tylko zapytaj.
6. **Rozwiąż metodami z zajęć.** Trzymaj się oznaczeń i twierdzeń z materiałów, bo takiego rozwiązania oczekuje prowadzący. Jeśli potrzebujesz czegoś spoza nich, napisz to i krótko uzasadnij.
7. **Sprawdź wynik** niezależnie: podstaw, policz inną drogą albo przetestuj na małym przypadku. W dowodzie sprawdź, czy użyto każdego założenia i czy żaden krok nie jest pominięty.

## Odpowiedź

- Przy użytych definicjach i twierdzeniach podaj źródło: plik i stronę, np. „Tw. 5.3 (AlgebraW05, s. 4)”. Podawaj tylko to, co faktycznie przeczytałeś, żeby użytkownik mógł to znaleźć.
- Jeśli w materiałach czegoś brakuje albo jest w nich błąd, powiedz to wprost.
- Wzory pisz w LaTeX-u.

Rozwiązań nie zapisuj w wiki bez prośby. Gdy użytkownik o to poprosi, zapisz je jako stronę w folderze przedmiotu, z linkiem `[[nazwa pliku]]` do źródła.
