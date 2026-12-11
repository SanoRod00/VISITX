# VisitX design (version 2)

Each `.dc.html` file is one screen: HTML with inline styles. Treat it as the exact spec for layout, wording, colours and sizes. Ignore the `<x-dc>`, `<helmet>` and `<script type="text/x-dc">` wrappers; they belong to the design tool. The PNG files show every screen at a glance.

## Screens

| Plan | Phone | Laptop | Who |
| --- | --- | --- | --- |
| V1 Join | Main.dc.html | JoinWide.dc.html | Tourist |
| V2 Choose your format | Format.dc.html | FormatWide.dc.html | Tourist |
| V3 Getting ready | Ready.dc.html | | Tourist |
| V4 Tour, sign language | TourSign.dc.html | TourSignWide.dc.html | Tourist |
| V4 Tour, audio | TourAudio.dc.html | | Tourist |
| V4 Tour, picture guide (calm) | TourPicture.dc.html | | Tourist |
| V5 Reply | Reply.dc.html | | Tourist |
| V6 Settings | Settings.dc.html | | Tourist |
| V7 Know before you go | KnowBefore.dc.html | | Tourist |
| V8 Alert | Alert.dc.html | | Tourist |
| V9 End of tour | End.dc.html | | Tourist |
| S1 Tours list | | StudioTours.dc.html | Manager |
| S2 Create content | | StudioCreate.dc.html | Manager |
| S3 Stops review | | StudioStops.dc.html | Manager |
| S4 Stop preview | | StudioPreview.dc.html | Manager |
| S5 Live tour control | GuideLive.dc.html | | Guide |
| S6 Impact | | StudioImpact.dc.html | Manager |

Screens without a laptop file use the phone layout centred, with a max width of about 480 px, on the same background. Large captions and text formats use the tour layout in amber and slate.

## Style (three ideas)

1. **Paper-cut forest + glass** (Join, Format, Ready, End): layered paper sheets from white to deep forest green, with palm fronds, drawn as one inline SVG. On a phone, a frosted glass card (white at 86%, backdrop blur) sits over it. On a laptop, a white rounded window with the form on the left and the forest on the right. Copy the SVG straight from the design files.
2. **Bento** (tour screens and the guide's live control): dark forest background, big rounded panels (24–36 px radius), a pill-shaped rail or dock, the media as the biggest panel, live captions as a white pill over the media. The picture guide uses the light version because it is the calm format.
3. **Dashboard** (Studio): forest page background, white window with 40 px radius, green sidebar with a large rounded top-right corner, amber "New tour" pill, quick-access cards with the first one filled green, then a list or table.

## Tokens

- Forest: #0B2A20 (dark background), #0F3D2E, #12342A and #1A4236 (dark panels), #14503C (sidebar), #1F6B43
- Amber accent: #F2A541 · Mint: #E4F2EA · Light background: #F4F7F3 · Card border: #E3E8E2
- Ink: #16211C · Secondary text: #3E4943 · On dark: #FBF7EF, muted #B9CEC3
- Format colours / tint / light: sign #5B21B6 / #EDE7FB / #C4B5FD · audio #1D4ED8 / #E6EEFD / #93B4FA · picture #1F6B43 / #E4F2EA / #8FD3A8 · captions #9A4A06 / #FBEEDC / #F2A541 · text #334155 / #EAEDF1 / #CBD5E1
- Alert red: #A4161A
- Fonts: Fraunces (headings), Inter (everything else)
- Shapes: pill buttons (999 px radius), cards 22–36 px radius, touch targets at least 44 px
