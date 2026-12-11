# VisitX design

These files are the agreed design. Each `.dc.html` file is one screen, written as HTML with inline styles: treat it as the exact spec for layout, wording, colours and sizes. Ignore the `<x-dc>`, `<helmet>` and `<script type="text/x-dc">` wrappers; they belong to the design tool.

## Screens

| Plan | File | Who |
| --- | --- | --- |
| V1 Join | Main.dc.html | Tourist |
| V2 Choose your format | Format.dc.html | Tourist |
| V3 Getting ready | Ready.dc.html | Tourist |
| V4 Tour, sign language | TourSign.dc.html | Tourist |
| V4 Tour, audio | TourAudio.dc.html | Tourist |
| V4 Tour, picture guide | TourPicture.dc.html | Tourist |
| V5 Reply | Reply.dc.html | Tourist |
| V6 Settings | Settings.dc.html | Tourist |
| V7 Know before you go | KnowBefore.dc.html | Tourist |
| V8 Alert | Alert.dc.html | Tourist |
| V9 End of tour | End.dc.html | Tourist |
| S1 Tours list | StudioTours.dc.html | Manager |
| S2 Create content | StudioCreate.dc.html | Manager |
| S3 Stops review | StudioStops.dc.html | Manager |
| S4 Stop preview | StudioPreview.dc.html | Manager |
| S5 Live tour control | GuideLive.dc.html | Guide |
| S6 Impact | StudioImpact.dc.html | Manager |

V4 large captions and text formats follow the same tour layout, in amber and slate.

## Tokens

- Forest green (primary): #0F3D2E · deeper fills #14503C, #1A6249
- Sunrise amber (accent): #F2A541
- Cream background: #FBF7EF · panel #F1ECE1 · lines #E2DCCF, #D5CDBD
- Ink: #16211C · secondary text #3E4943, #4F5A54
- Format colours (each with its tint):
  - sign #5B21B6 / #EDE7FB
  - audio #1D4ED8 / #E6EEFD
  - picture #1F6B43 / #E4F2EA
  - captions #9A4A06 / #FBEEDC
  - text #334155 / #EAEDF1
- Alert red: #A4161A
- Fonts: Fraunces (headings, 600/700), Inter (everything else, 400–700)
- Radius: 12–20 px on cards and buttons; touch targets at least 44 px
