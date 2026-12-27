## 🧍 棒人間工房

### 位置と視線を見比べる

これは架空の棒人間を使った模式図である。舞台の演者と観客、椅子に座る人と対面・後方の人を選び、位置・視線の向きの違いを見る。実在する人物・写真・身体計測・施術方法は扱わない。横軸は右、縦軸は上。視線角は +x を0°、反時計回りを正（−180〜180°）とする。線の向きは色と「誰→どこ」の名札で示す。数値は二点の幾何による模式座標で、距離の単位・視野・見え方・実際の人体寸法を示さない。

五感は眼（視覚）、耳（聴覚）、鼻（嗅覚）、舌（味覚）、皮膚（触覚・手の例）の位置を模式的に示す。色の点線は名前の対応であり、刺激の伝搬・感度・感覚器の機能・視線追跡を計測していない。図は [SSIS の spatial_paths](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/769869c3a7b3c8e50fc5d1a3065cad1e315c6a31/ssislib/spatial_paths.py) と [DRAgoWing spatial_figure](https://github.com/myon-bioinformatics/DRAgoWing/blob/4fa6921ed923ca17e63f61d0c5897ba816fd44ac/dragowing.py)、画面選択と保存は [PSWB interactive_preview](https://github.com/myon-bioinformatics/PySaiyanWeBoo/blob/a1d4d6cae1febefb1c6380c6bfd53f96d08b78c3/pswlib/interactive_preview.py) の既存機能。別の描画器・人体モデル・センサーはない。

```toon
preview:
  layout: standard
  revision: stick-scene/1
  seed: 0
  direction: true
  slider: true
  choices: true
  spell: true
  buttons[2]{action,label}:
    reset,最初へ
    next,次の場面
  frames[5]:
    - label: 舞台：互いに向く
      screen:
        spatial:
          title: 舞台：視線が互いに向く
          x_title: 横の位置（模式座標）
          y_title: 高さ（模式座標）
          show_anchors: false
          legend_orientation: h
          elements[8]:
            - type: circle
              name: 演者（頭）
              center[2]: -0.15,3
              rx: 0.27
              steps: 24
              color: "#287bdb"
              width: 3
            - type: polyline
              name: 演者（体・手足）
              points[9]:
                - [2]: -0.63,2.1300000000000003
                - [2]: -0.15,2.45
                - [2]: 0.32999999999999996,2.1300000000000003
                - [2]: -0.15,2.45
                - [2]: -0.15,2.76
                - [2]: -0.15,1.62
                - [2]: -0.6,0.1
                - [2]: -0.15,1.62
                - [2]: 0.30000000000000004,0.1
              color: "#287bdb"
              width: 3
              dash: solid
            - type: circle
              name: 観客（頭）
              center[2]: 4.15,2
              rx: 0.27
              steps: 24
              color: "#d94f3d"
              width: 3
            - type: polyline
              name: 観客（座位・手足）
              points[8]:
                - [2]: 4.15,1.76
                - [2]: 4.15,1.5
                - [2]: 3.6300000000000003,1.08
                - [2]: 4.15,1.5
                - [2]: 4.15,1.05
                - [2]: 3.5000000000000004,1.05
                - [2]: 3.5000000000000004,0.1
                - [2]: 3.3000000000000003,0.1
              color: "#d94f3d"
              width: 3
              dash: solid
            - type: polyline
              name: 椅子（模式）
              points[7]:
                - [2]: 4.57,1.63
                - [2]: 4.57,0.99
                - [2]: 3.5000000000000004,0.99
                - [2]: 3.5000000000000004,0
                - [2]: 3.5000000000000004,0.99
                - [2]: 4.57,0.99
                - [2]: 4.57,0
              color: "#8795a2"
              width: 2
              dash: solid
            - type: line
              name: 舞台と床（模式）
              points[2]:
                - [2]: -1,0
                - [2]: 5,0
              color: "#8795a2"
              width: 2
              dash: solid
            - type: line
              name: 演者→観客 -14.0°
              points[2]:
                - [2]: 0,3
                - [2]: 2,2.5
              color: "#287bdb"
              width: 3
              dash: dash
            - type: line
              name: 観客→演者 166.0°
              points[2]:
                - [2]: 4,2
                - [2]: 2,2.5
              color: "#d94f3d"
              width: 3
              dash: dash
    - label: 舞台：演者は正面の別方向
      screen:
        spatial:
          title: 舞台：演者が別方向を向く
          x_title: 横の位置（模式座標）
          y_title: 高さ（模式座標）
          show_anchors: false
          legend_orientation: h
          elements[8]:
            - type: circle
              name: 演者（頭）
              center[2]: -0.15,3
              rx: 0.27
              steps: 24
              color: "#287bdb"
              width: 3
            - type: polyline
              name: 演者（体・手足）
              points[9]:
                - [2]: -0.63,2.1300000000000003
                - [2]: -0.15,2.45
                - [2]: 0.32999999999999996,2.1300000000000003
                - [2]: -0.15,2.45
                - [2]: -0.15,2.76
                - [2]: -0.15,1.62
                - [2]: -0.6,0.1
                - [2]: -0.15,1.62
                - [2]: 0.30000000000000004,0.1
              color: "#287bdb"
              width: 3
              dash: solid
            - type: circle
              name: 観客（頭）
              center[2]: 4.15,2
              rx: 0.27
              steps: 24
              color: "#d94f3d"
              width: 3
            - type: polyline
              name: 観客（座位・手足）
              points[8]:
                - [2]: 4.15,1.76
                - [2]: 4.15,1.5
                - [2]: 3.6300000000000003,1.08
                - [2]: 4.15,1.5
                - [2]: 4.15,1.05
                - [2]: 3.5000000000000004,1.05
                - [2]: 3.5000000000000004,0.1
                - [2]: 3.3000000000000003,0.1
              color: "#d94f3d"
              width: 3
              dash: solid
            - type: polyline
              name: 椅子（模式）
              points[7]:
                - [2]: 4.57,1.63
                - [2]: 4.57,0.99
                - [2]: 3.5000000000000004,0.99
                - [2]: 3.5000000000000004,0
                - [2]: 3.5000000000000004,0.99
                - [2]: 4.57,0.99
                - [2]: 4.57,0
              color: "#8795a2"
              width: 2
              dash: solid
            - type: line
              name: 舞台と床（模式）
              points[2]:
                - [2]: -1,0
                - [2]: 5,0
              color: "#8795a2"
              width: 2
              dash: solid
            - type: line
              name: 演者→別方向 0.0°
              points[2]:
                - [2]: 0,3
                - [2]: 2,3
              color: "#287bdb"
              width: 3
              dash: dash
            - type: line
              name: 観客→演者 166.0°
              points[2]:
                - [2]: 4,2
                - [2]: 2,2.5
              color: "#d94f3d"
              width: 3
              dash: dash
    - label: メイク：座る人と対面する人
      screen:
        spatial:
          title: メイク：人の位置の模式例
          x_title: 横の位置（模式座標）
          y_title: 高さ（模式座標）
          show_anchors: false
          legend_orientation: h
          elements[8]:
            - type: circle
              name: 座る人（頭）
              center[2]: -0.15,2
              rx: 0.27
              steps: 24
              color: "#287bdb"
              width: 3
            - type: polyline
              name: 座る人（座位・手足）
              points[8]:
                - [2]: -0.15,1.76
                - [2]: -0.15,1.5
                - [2]: 0.37,1.08
                - [2]: -0.15,1.5
                - [2]: -0.15,1.05
                - [2]: 0.5,1.05
                - [2]: 0.5,0.1
                - [2]: 0.7,0.1
              color: "#287bdb"
              width: 3
              dash: solid
            - type: polyline
              name: 椅子（模式）
              points[7]:
                - [2]: -0.57,1.63
                - [2]: -0.57,0.99
                - [2]: 0.5,0.99
                - [2]: 0.5,0
                - [2]: 0.5,0.99
                - [2]: -0.57,0.99
                - [2]: -0.57,0
              color: "#8795a2"
              width: 2
              dash: solid
            - type: circle
              name: 対面する人（頭）
              center[2]: 2.15,3
              rx: 0.27
              steps: 24
              color: "#d94f3d"
              width: 3
            - type: polyline
              name: 対面する人（体・手足）
              points[9]:
                - [2]: 1.67,2.1300000000000003
                - [2]: 2.15,2.45
                - [2]: 2.63,2.1300000000000003
                - [2]: 2.15,2.45
                - [2]: 2.15,2.76
                - [2]: 2.15,1.62
                - [2]: 1.7,0.1
                - [2]: 2.15,1.62
                - [2]: 2.6,0.1
              color: "#d94f3d"
              width: 3
              dash: solid
            - type: line
              name: 床
              points[2]:
                - [2]: -1,0
                - [2]: 3,0
              color: "#8795a2"
              width: 2
              dash: solid
            - type: line
              name: 座る人→相手 26.6°
              points[2]:
                - [2]: 0,2
                - [2]: 1,2.5
              color: "#287bdb"
              width: 3
              dash: dash
            - type: line
              name: 対面する人→相手 -153.4°
              points[2]:
                - [2]: 2,3
                - [2]: 1,2.5
              color: "#d94f3d"
              width: 3
              dash: dash
    - label: 散髪・整髪：座る人と後ろの人
      screen:
        spatial:
          title: 散髪・整髪：人の位置の模式例
          x_title: 横の位置（模式座標）
          y_title: 高さ（模式座標）
          show_anchors: false
          legend_orientation: h
          elements[8]:
            - type: circle
              name: 座る人（頭）
              center[2]: -0.15,2
              rx: 0.27
              steps: 24
              color: "#287bdb"
              width: 3
            - type: polyline
              name: 座る人（座位・手足）
              points[8]:
                - [2]: -0.15,1.76
                - [2]: -0.15,1.5
                - [2]: 0.37,1.08
                - [2]: -0.15,1.5
                - [2]: -0.15,1.05
                - [2]: 0.5,1.05
                - [2]: 0.5,0.1
                - [2]: 0.7,0.1
              color: "#287bdb"
              width: 3
              dash: solid
            - type: polyline
              name: 椅子（模式）
              points[7]:
                - [2]: -0.57,1.63
                - [2]: -0.57,0.99
                - [2]: 0.5,0.99
                - [2]: 0.5,0
                - [2]: 0.5,0.99
                - [2]: -0.57,0.99
                - [2]: -0.57,0
              color: "#8795a2"
              width: 2
              dash: solid
            - type: circle
              name: 後ろの人（頭）
              center[2]: -2.15,3
              rx: 0.27
              steps: 24
              color: "#d94f3d"
              width: 3
            - type: polyline
              name: 後ろの人（体・手足）
              points[9]:
                - [2]: -2.63,2.1300000000000003
                - [2]: -2.15,2.45
                - [2]: -1.67,2.1300000000000003
                - [2]: -2.15,2.45
                - [2]: -2.15,2.76
                - [2]: -2.15,1.62
                - [2]: -2.6,0.1
                - [2]: -2.15,1.62
                - [2]: -1.7,0.1
              color: "#d94f3d"
              width: 3
              dash: solid
            - type: line
              name: 床
              points[2]:
                - [2]: -3,0
                - [2]: 2,0
              color: "#8795a2"
              width: 2
              dash: solid
            - type: line
              name: 座る人→前方 0.0°
              points[2]:
                - [2]: 0,2
                - [2]: 2,2
              color: "#287bdb"
              width: 3
              dash: dash
            - type: line
              name: 後ろの人→頭方向 -26.6°
              points[2]:
                - [2]: -2,3
                - [2]: 0,2
              color: "#d94f3d"
              width: 3
              dash: dash
    - label: 五感：感覚器の位置と種類
      screen:
        spatial:
          title: 五感：位置の模式図（信号・感度は未測定）
          x_title: 横の位置（模式座標）
          y_title: 高さ（模式座標）
          show_anchors: false
          legend_orientation: h
          elements[9]:
            - type: circle
              name: 頭（模式）
              center[2]: 0,3
              rx: 0.54
              steps: 32
              color: "#8795a2"
              width: 3
            - type: polyline
              name: 体・手足（模式）
              points[10]:
                - [2]: 0,2.46
                - [2]: 0,1.9
                - [2]: -0.9,1.5
                - [2]: 0,1.9
                - [2]: 0.9,1.5
                - [2]: 0,1.9
                - [2]: 0,0.9
                - [2]: -0.5,0
                - [2]: 0,0.9
                - [2]: 0.5,0
              color: "#8795a2"
              width: 3
              dash: solid
            - type: circle
              name: 眼（位置の模式）
              center[2]: -0.18,3.12
              rx: 0.07
              steps: 24
              color: "#287bdb"
              width: 3
            - type: circle
              name: 眼
              center[2]: 0.18,3.12
              rx: 0.07
              steps: 24
              color: "#287bdb"
              width: 3
            - type: line
              name: 視覚：眼
              points[2]:
                - [2]: 0.18,3.12
                - [2]: 1.5,3.65
              color: "#287bdb"
              width: 3
              dash: dash
            - type: line
              name: 聴覚：耳
              points[2]:
                - [2]: 0.53,3
                - [2]: 1.5,3.15
              color: "#d94f3d"
              width: 3
              dash: dash
            - type: line
              name: 嗅覚：鼻
              points[2]:
                - [2]: 0,2.99
                - [2]: -1.5,3.1
              color: "#2c9e6b"
              width: 3
              dash: dash
            - type: line
              name: 味覚：舌（口内）
              points[2]:
                - [2]: 0,2.81
                - [2]: -1.5,2.6
              color: "#7c3aed"
              width: 3
              dash: dash
            - type: line
              name: 触覚：皮膚（手の例）
              points[2]:
                - [2]: 0.9,1.5
                - [2]: 1.5,1.3
              color: "#b87920"
              width: 3
              dash: dash
```
