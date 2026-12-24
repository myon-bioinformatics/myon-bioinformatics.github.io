# 🌍 World (prototype)

ショット（場面）をスクロールして進み、2 つの階を歩くいちばん小さなワールドです。この原稿が `world.py example world` とテストの見本になります。

```toon
world:
  id: demo
  title: World (prototype)
  zoom_max: 4
  shots[4]{id,label,title,body,bg}:
    gate,SHOT 01,Arrive,"One page, no page changes. Scroll to move the camera through the shots.","#0d1f3a"
    hall,SHOT 02,Look around,"Each shot is data: a label, a title, a text and a color. Python writes the HTML and CSS.","#164a41"
    deck,SHOT 03,Zoom in,The only JavaScript marks what is on screen; CSS reacts to that mark.,"#5a2a1a"
    exit,SHOT 04,Find it,Scrolling reaches the information you came for.,"#2a2a5a"
  board:
    title: INFO
    items[7]:
      - text: "Gate: wait about 10 min"
      - text: Show starts
        at: "10:30"
      - text: Guided walk
        at: "14:00"
      - text: Last entry
        at: "17:30"
      - text: London lunch
        at: "12:00"
        zone: london
      - text: Open hours
        gauge:
          from: "09:00"
          to: "18:00"
          cells: 10
          glyphs: hourglass
      - text: Daylight
        gauge:
          from: "06:00"
          to: "22:00"
          cells: 8
          glyphs: moon
    shared_issue: myon-bioinformatics/PySaiyanWeBoo/110
    post: true
    offset_label: true
    zones[3]{id,label,tz}:
      tokyo,Tokyo,Asia/Tokyo
      london,London,Europe/London
      ny,New York,America/New_York
```

## 1F

```toon
floor:
  id: 1f
  label: 1F
  width: 960
  height: 640
  spots[4]{id,x,y,label,category,body}:
    gate,120,320,Gate,info,Entrance and help desk.
    hall,480,320,Hall,info,The central hall connects every area.
    cafe,800,160,Cafe,food,Drinks and light meals.
    shop,800,480,Shop,food,Snacks and souvenirs.
  actors[4]:
    - id: farmer
      emoji: 🧑‍🌾
      label: Farmer
      body: Walks at a steady pace and stops to look around. Tap to ask.
    - id: cat
      emoji: 🐈
      label: Cat
      body: Wanders; no destination.
      speed: 64
    - id: duck
      emoji: 🦆
      label: Duck
      body: Slow and sure.
      speed: 32
    - id: robot
      emoji: 🤖
      label: Robot
      body: Moves in straight lines at constant speed.
      speed: 56
  player:
    emoji: 🧙
    x: 120
    y: 320
```

## 2F

```toon
floor:
  id: 2f
  label: 2F
  width: 960
  height: 640
  spots[2]{id,x,y,label,category,body}:
    deck,240,160,Deck,info,Open-air deck with a view of the hall.
    lab,720,400,Lab,info,Hands-on corner for the curious.
  actors[1]{id,emoji,label,body,speed}:
    owl,🦉,Owl,Keeps the deck company.,40
```
