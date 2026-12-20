# Co ma osiągnąć Affinity Field

**Cel gry.** Po doświadczeniu postać potrafi zmienić decyzję w nowej sytuacji z podobnymi wskazówkami. Zachowuje własne preferencje i możliwość wiarygodnej pomyłki. Kiedy dwie rzeczy wyglądają dla niej identycznie, nie powinna znać ukrytej odpowiedzi. Stan chwilowy pozostaje w silniku.

Przykład. NPC pił wino na kredyt. Jeśli później zobaczył osad i poczuł mdłości, może odrzucić podobne wino kupowane za gotówkę. Jeśli oberwał przez nieuczciwe rozliczenie, może woleć to wino od zakupu zupełnie innej rzeczy na podobny kredyt. Oba zakończenia mają ten sam znak i siłę. Wybór może pozostać bez zmian, gdy wcześniejsza preferencja jest mocna.

## Próba ustalona przed pomiarem

1. Zachowujemy wyuczony punkt wyjścia z 184 opisów i cech postaci. Tekst widocznej rzeczy i sposób działania trafiają do zamrożonego enkodera. Żadna współrzędna nie nazywa zagrożenia. Nie modyfikujemy pętli symulacji ani pamięci dokładnej.
2. Odrębne, syntetyczne sceny RPG w języku angielskim. 16 do rozwoju i 32 do ostatniej próby (dwa zestawy po 16 w ośmiu innych tematach). Parametry wybieramy tylko na rozwojowych. Dwie postacie pominięte w uczeniu preferencji, Branic i Halgrim. Powtórzenie sceny z inną postacią nie daje drugiej niezależnej historii.
3. Z tego samego stanu wymuszamy doświadczenie źródłowe. Dopiero po nim postać dostaje skutek i jedno zdanie obserwacji. Nie dostaje etykiety, który aspekt był winny. W drugiej gałęzi podmieniamy wyłącznie obserwację. Testujemy dwie nowe oferty (podobna rzecz albo podobna czynność) oraz odległą kontrolę. Żadna z trzech nie jest kotwicą, wynikiem treningu ani wpisem dokładnym. Dopuszczamy geometrię znanych w świecie źródeł bez ocen. Osobno sprawdzimy brak ich pokrycia.
4. Porównujemy pamięć tylko po identyfikatorze, dotychczasowe pole z impactem, nowy wariant bez obserwacji i z obserwacją. Diagnostycznie sprawdzamy także przekazanie poprawnego aspektu wprost. Ta ostatnia kontrola nie jest kandydatem do gry.
5. Silny skutek to −1 × 1. Słaby to −1 × 0,2. Porównujemy cztery takie same słabe skutki co krok z czterema co dziesięć kroków, zawsze zaraz po ostatnim. Bramka 0,5, okres połowicznego zaniku śladu 12, preferencji 24, tempo uczenia 0,30. Kontrole obejmują ciszę, jeden słaby impuls, przeciwny znak, odtworzenie i izolację postaci.

## Jak rozstrzygamy

Robocze progi dla tego PoC są decyzją projektową. Nie stanowią normy psychologicznej. Wszystkie obowiązują równocześnie.

- **Wybór.** Po silnej szkodzie co najmniej 50% par scena–postać ma dać obie właściwe decyzje. Gdy obserwacja obciąża rzecz, NPC wybiera drugą ofertę. Gdy obciąża działanie, wybiera pierwszą. Po częstych słabych skutkach próg wynosi 35%. Liczymy wszystkie pary z zastanymi ocenami bez wyrównywania kosztów. Remisu nie uznajemy za sukces. Osobno podamy wynik dla początkowej różnicy do 0,05.
- **Kierunek.** W co najmniej 70% gałęzi po silnej szkodzie spadek oceny właściwej oferty przewyższa spadek drugiej o co najmniej 0,02. Po częstych słabych skutkach wymagamy 60%. To odróżnia realny ruch pola od wygranej o błąd zaokrąglenia.
- **Selektywność.** Po silnym i po częstym bodźcu w co najmniej 95% przypadków bezwzględny ruch dalekiej kontroli nie przekracza 0,02. Raportujemy też wpływ na błędnie podobną ofertę.
- **Niezmienniki.** Oceny początkowe są zachowane. Cisza od startu, jeden słaby skutek i rzadkie słabe skutki od startu nie zmieniają ocen (tolerancja 1e-12). Dodatni sygnał nie może obniżać ocen od startu. Zapis i odczyt zachowują zmianę i ślad. Brak skutku nie może ujawniać przyszłości.

## Jak wykorzystamy wynik

[Wyniki, nieudane próby, integracja i następne eksperymenty](credit_pl.md)

Jeśli pomyłki znikają po wskazaniu aspektu, poprawiamy odczyt obserwacji. Jeżeli mimo dobrego kierunku zachowanie stoi w miejscu, badamy zasięg, pokrycie i różnice początkowe. Przy nadmiernym wpływie na obce sytuacje zawężamy transfer. Każda zmiana wybrana po obejrzeniu testu wymaga nowych scen do potwierdzenia. Dopiero później można oceniać dłuższe historie i zgodność z ludzkimi wyborami.
