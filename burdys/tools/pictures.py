"""Ready-made drawings on a 160 x 100 canvas (y goes down). Painted in order, so later shapes lie on top.

Each shape is (part, shape, numbers, colour). Parts with the same name are recoloured together.
"""
import math

from ..config import fold

SKY = [("sky", "rect", [0, 0, 160, 80], "sky blue"), ("grass", "rect", [0, 78, 160, 100], "lime")]
SUN = [("sun", "circle", [142, 16, 9], "yellow")]


def tree(x, y, s=1.0):
    """A tree whose trunk stands at (x, y)."""
    return [("trunk", "rect", [x - 3 * s, y - 24 * s, x + 3 * s, y], "brown"),
            ("leaves", "circle", [x - 8 * s, y - 29 * s, 9 * s], "green"),
            ("leaves", "circle", [x + 8 * s, y - 29 * s, 9 * s], "green"),
            ("leaves", "circle", [x, y - 38 * s, 12 * s], "green")]


def oval(x, y, rx, ry):
    return [round(v, 1) for a in range(20) for v in (x + rx * math.cos(a * math.pi / 10), y + ry * math.sin(a * math.pi / 10))]


def star(x, y, r):
    """A five-pointed star with its middle at (x, y)."""
    return [round(v, 1) for i in range(10) for v in (x + (r, r * 0.42)[i % 2] * math.sin(i * math.pi / 5),
                                                     y - (r, r * 0.42)[i % 2] * math.cos(i * math.pi / 5))]


def window(x, y, w=13, h=14):
    return [("window frame", "rect", [x, y, x + w, y + h], "white"),
            ("window glass", "rect", [x + 1.5, y + 1.5, x + w - 1.5, y + h - 1.5], "light blue"),
            ("window bars", "line", [x + w / 2, y + 1.5, x + w / 2, y + h - 1.5], "white"),
            ("window bars", "line", [x + 1.5, y + h / 2, x + w - 1.5, y + h / 2], "white")]


HOUSE = SKY + SUN + tree(22, 86) + [
    ("path", "polygon", [76, 86, 86, 86, 96, 100, 66, 100], "gray"),
    ("chimney", "rect", [98, 14, 106, 36], "brown"), ("chimney top", "rect", [96.5, 12, 107.5, 16], "dark gray"),
    ("wall", "rect", [48, 42, 114, 86], "cream"),
    ("roof", "polygon", [42, 43, 81, 13, 120, 43], "red"),
    ("attic window", "circle", [81, 32, 4.5], "white"), ("window glass", "circle", [81, 32, 3], "light blue"),
    *window(54, 52), *window(95, 52),
    ("door frame", "rect", [74, 60, 88, 86], "white"), ("door", "rect", [75.5, 61.5, 86.5, 86], "dark red"),
    ("door knob", "circle", [84, 75, 1], "gold"),
    ("bush", "circle", [56, 84, 5], "green"), ("bush", "circle", [106, 84, 5], "green")]

TREE = SKY + SUN + [
    ("trunk", "polygon", [73, 90, 76, 50, 84, 50, 87, 90], "brown"),
    ("leaves", "circle", [62, 44, 17], "green"), ("leaves", "circle", [98, 44, 17], "green"),
    ("leaves", "circle", [70, 26, 17], "green"), ("leaves", "circle", [91, 26, 17], "green"),
    ("leaves", "circle", [80, 40, 18], "green"),
    *[("apples", "circle", [x, y, 2.2], "red") for x, y in ((60, 40), (74, 24), (92, 30), (102, 46), (80, 46))]]

CASTLE = SKY + SUN + [
    ("back tower", "rect", [69, 22, 91, 60], "gray"), ("roof", "polygon", [65, 23, 80, 4, 95, 23], "red"),
    ("windows", "rect", [78, 29, 82, 38], "black"),
    ("wall", "rect", [38, 48, 122, 86], "gray"),
    *[("wall", "rect", [x, 42, x + 7, 50], "gray") for x in (50, 63, 76.5, 90, 103)],
    ("towers", "rect", [26, 34, 46, 88], "dark gray"), ("towers", "rect", [114, 34, 134, 88], "dark gray"),
    ("roof", "polygon", [22, 35, 36, 14, 50, 35], "red"), ("roof", "polygon", [110, 35, 124, 14, 138, 35], "red"),
    ("windows", "rect", [34, 44, 38, 53], "black"), ("windows", "rect", [122, 44, 126, 53], "black"),
    ("flags", "line", [36, 14, 36, 4], "black"), ("flags", "line", [124, 14, 124, 4], "black"),
    ("flags", "polygon", [36.5, 4, 46, 6.5, 36.5, 9], "gold"), ("flags", "polygon", [124.5, 4, 134, 6.5, 124.5, 9], "gold"),
    ("gate", "circle", [80, 68, 9], "brown"), ("gate", "rect", [71, 68, 89, 86], "brown"),
    *[("gate bars", "line", [x, 62, x, 86], "black") for x in (75.5, 80, 84.5)],
    ("path", "polygon", [71, 87, 89, 87, 102, 100, 58, 100], "cream")]

CAR = [("sky", "rect", [0, 0, 160, 72], "sky blue")] + SUN + [
    ("road", "rect", [0, 70, 160, 100], "dark gray"),
    *[("road lines", "rect", [x, 89, x + 18, 92], "white") for x in (8, 48, 88, 128)],
    ("body", "polygon", [46, 48, 60, 28, 98, 28, 114, 48], "red"),
    ("body", "polygon", [24, 72, 25, 53, 46, 47, 114, 47, 134, 52, 138, 60, 138, 72], "red"),
    ("windows", "polygon", [53, 46, 63, 32, 77, 32, 77, 46], "white"),
    ("windows", "polygon", [81, 46, 81, 32, 96, 32, 107, 46], "white"),
    ("door line", "line", [79, 48, 79, 70], "black"), ("handle", "line", [70, 53, 75, 53], "black"),
    ("headlight", "circle", [134, 58, 2.6], "yellow"), ("back light", "rect", [24.5, 56, 28, 62], "orange"),
    ("bumper", "rect", [22, 69, 140, 73], "gray"),
    ("tyres", "circle", [49, 73, 10.5], "black"), ("tyres", "circle", [111, 73, 10.5], "black"),
    ("wheels", "circle", [49, 73, 5], "gray"), ("wheels", "circle", [111, 73, 5], "gray")]

CAT = [("background", "rect", [0, 0, 160, 80], "cream"), ("floor", "rect", [0, 79, 160, 100], "brown"),
       ("fur", "polygon", [98, 88, 116, 82, 124, 66, 122, 50, 128, 48, 132, 66, 124, 86, 104, 94], "orange"),
       ("fur", "circle", [80, 72, 22], "orange"), ("belly", "circle", [80, 76, 12], "white"),
       ("fur", "polygon", [60, 30, 60, 6, 78, 18], "orange"), ("fur", "polygon", [100, 30, 100, 6, 82, 18], "orange"),
       ("inner ears", "polygon", [63, 22, 63, 12, 71, 18], "pink"), ("inner ears", "polygon", [97, 22, 97, 12, 89, 18], "pink"),
       ("fur", "circle", [80, 34, 21], "orange"),
       ("eyes", "circle", [72, 31, 4.5], "white"), ("eyes", "circle", [88, 31, 4.5], "white"),
       ("pupils", "circle", [72.5, 31.5, 2.2], "black"), ("pupils", "circle", [87.5, 31.5, 2.2], "black"),
       ("nose", "polygon", [77, 39, 83, 39, 80, 42.5], "pink"),
       ("mouth", "line", [80, 43, 80, 45.5, 75, 47.5], "black"), ("mouth", "line", [80, 45.5, 85, 47.5], "black"),
       *[("whiskers", "line", v, "black") for v in ([68, 41, 48, 37], [68, 43, 48, 45], [92, 41, 112, 37], [92, 43, 112, 45])],
       ("fur", "circle", [68, 92, 6], "orange"), ("fur", "circle", [92, 92, 6], "orange")]

SWORD = [("background", "rect", [0, 0, 160, 100], "blue gray"),
         ("blade", "polygon", [73, 64, 73, 16, 80, 4, 87, 16, 87, 64], "gray"),
         ("blade shine", "polygon", [80, 4, 87, 16, 87, 64, 80, 64], "white"),
         ("guard", "rect", [56, 63, 104, 70], "gold"), ("guard", "circle", [56, 66.5, 4.5], "gold"),
         ("guard", "circle", [104, 66.5, 4.5], "gold"),
         ("handle", "rect", [75.5, 70, 84.5, 89], "brown"),
         *[("handle wrap", "line", [76, y, 84, y - 3], "black") for y in (76, 81, 86)],
         ("pommel", "circle", [80, 92, 5], "gold"), ("gem", "circle", [80, 92, 2.5], "red"),
         ("gem", "circle", [80, 66.5, 2.5], "red")]

DRAGON = SKY + SUN + [
    ("wings", "polygon", [76, 50, 60, 10, 46, 22, 28, 18, 34, 34, 20, 42, 42, 46, 58, 62], "dark red"),
    ("body", "polygon", [40, 72, 18, 80, 6, 70, 14, 92, 34, 92, 58, 84], "red"),
    ("spikes", "polygon", [6, 72, 2, 60, 15, 70], "gold"),
    ("body", "circle", [66, 68, 21], "red"), ("belly", "circle", [73, 73, 13], "gold"),
    ("body", "polygon", [74, 62, 84, 30, 100, 24, 104, 38, 94, 44, 86, 72], "red"),
    ("spikes", "polygon", [78, 46, 70, 40, 81, 38], "gold"), ("spikes", "polygon", [82, 34, 75, 25, 88, 28], "gold"),
    ("horns", "polygon", [96, 22, 90, 6, 103, 18], "cream"), ("horns", "polygon", [104, 20, 102, 5, 111, 19], "cream"),
    ("body", "circle", [104, 29, 12], "red"), ("body", "polygon", [106, 20, 128, 25, 129, 32, 106, 34], "red"),
    ("body", "polygon", [104, 36, 124, 37, 122, 41, 102, 41], "red"),
    ("eye", "circle", [107, 25, 3.4], "yellow"), ("pupil", "circle", [108, 25, 1.4], "black"),
    ("nostril", "circle", [124, 27.5, 1], "black"),
    ("fire", "polygon", [128, 34, 144, 26, 141, 33, 157, 32, 147, 39, 156, 46, 141, 43, 137, 49], "orange"),
    ("flame", "polygon", [130, 35, 142, 32, 145, 37, 138, 42], "yellow"),
    ("body", "rect", [52, 80, 62, 93], "red"), ("body", "rect", [74, 80, 84, 93], "red"),
    ("claws", "polygon", [50, 95, 53, 89, 63, 89, 66, 95], "gold"), ("claws", "polygon", [72, 95, 75, 89, 85, 89, 88, 95], "gold")]

KNIGHT = SKY + [
    ("cape", "polygon", [66, 38, 94, 38, 106, 88, 54, 88], "red"),
    ("armour", "rect", [67, 66, 78, 92], "gray"), ("armour", "rect", [82, 66, 93, 92], "gray"),
    ("boots", "rect", [63, 89, 78, 95], "dark gray"), ("boots", "rect", [82, 89, 97, 95], "dark gray"),
    ("armour", "rect", [64, 36, 96, 70], "gray"), ("belt", "rect", [64, 62, 96, 66], "brown"),
    ("buckle", "rect", [77, 61, 83, 67], "gold"),
    ("plume", "polygon", [78, 12, 66, 2, 84, 3, 92, 10], "red"),
    ("armour", "circle", [80, 23, 14], "gray"), ("armour", "rect", [66, 23, 94, 36], "gray"),
    ("visor", "rect", [69, 21, 91, 26], "black"),
    *[("visor holes", "line", [x, 29, x, 34], "black") for x in (75, 80, 85)],
    ("armour", "polygon", [96, 39, 112, 54, 107, 60, 94, 50], "gray"),
    ("blade", "polygon", [107, 50, 107, 14, 110, 7, 113, 14, 113, 50], "white"),
    ("guard", "rect", [100, 49, 120, 53], "gold"), ("sword handle", "rect", [108, 53, 112, 63], "brown"),
    ("gauntlet", "circle", [110, 57, 4.5], "dark gray"),
    ("shield edge", "polygon", [36, 40, 70, 40, 70, 60, 53, 80, 36, 60], "gold"),
    ("shield", "polygon", [39, 43, 67, 43, 67, 59, 53, 75.5, 39, 59], "blue"),
    ("shield cross", "rect", [50.5, 43.5, 55.5, 71], "white"), ("shield cross", "rect", [39.5, 52, 66.5, 57], "white")]

WAVES = [v for x in range(0, 161, 10) for v in (x, 84 if x % 20 else 80)]
SHIP = [("sky", "rect", [0, 0, 160, 76], "sky blue"), *SUN, ("sea", "rect", [0, 74, 160, 100], "blue"),
        ("masts", "rect", [48, 18, 50.5, 68], "brown"), ("masts", "rect", [78.5, 6, 81.5, 68], "brown"),
        ("masts", "rect", [112, 22, 114.5, 68], "brown"), ("bowsprit", "line", [24, 62, 6, 50], "brown"),
        ("sails", "polygon", [66, 16, 94, 16, 97, 23, 96, 31, 64, 31, 63, 23], "white"),
        ("sails", "polygon", [61, 34, 99, 34, 103, 44, 101, 56, 59, 56, 57, 44], "white"),
        ("sails", "polygon", [38, 25, 55, 25, 55, 50, 36, 50, 34, 38], "cream"),
        ("sails", "polygon", [106, 30, 122, 30, 125, 40, 124, 52, 105, 52], "cream"),
        ("flag", "rect", [81.5, 3, 97, 12], "black"), ("skull", "circle", [89, 6.7, 2.4], "white"),
        ("bones", "line", [85, 10.3, 93, 10.3], "white"),
        ("hull", "polygon", [22, 60, 38, 66, 116, 66, 124, 56, 142, 56, 133, 90, 40, 90], "brown"),
        ("stripe", "line", [30, 70, 137, 70], "gold"),
        *[("gun ports", "rect", [x, 73, x + 6, 78], "black") for x in (48, 64, 80, 96, 112)],
        ("waves", "polygon", [*WAVES, 160, 100, 0, 100], "light blue")]

ROBOT = [("background", "rect", [0, 0, 160, 84], "lavender"), ("floor", "rect", [0, 84, 160, 100], "gray"),
         ("antenna", "line", [80, 6, 80, 15], "dark gray"), ("antenna light", "circle", [80, 5, 3.2], "red"),
         ("ears", "rect", [54, 21, 61, 33], "dark gray"), ("ears", "rect", [99, 21, 106, 33], "dark gray"),
         ("head", "rect", [60, 14, 100, 40], "blue gray"),
         ("eyes", "circle", [71, 24, 5.2], "white"), ("eyes", "circle", [89, 24, 5.2], "white"),
         ("pupils", "circle", [71, 24, 2.4], "black"), ("pupils", "circle", [89, 24, 2.4], "black"),
         ("mouth", "rect", [68, 32, 92, 37], "black"), *[("teeth", "line", [x, 32.5, x, 36.5], "white") for x in (74, 80, 86)],
         ("neck", "rect", [75, 40, 85, 45], "dark gray"),
         ("arms", "rect", [43, 47, 54, 54], "dark gray"), ("arms", "rect", [106, 47, 117, 54], "dark gray"),
         ("arms", "rect", [43, 54, 50, 70], "dark gray"), ("arms", "rect", [110, 54, 117, 70], "dark gray"),
         ("hands", "circle", [46.5, 74, 5], "red"), ("hands", "circle", [113.5, 74, 5], "red"),
         ("body", "rect", [54, 45, 106, 78], "blue gray"), ("screen", "rect", [63, 50, 97, 65], "black"),
         ("heartbeat", "line", [65, 58, 72, 58, 75, 53, 79, 62, 82, 58, 95, 58], "lime"),
         ("red button", "circle", [70, 71.5, 2.6], "red"), ("yellow button", "circle", [80, 71.5, 2.6], "yellow"),
         ("green button", "circle", [90, 71.5, 2.6], "green"),
         ("legs", "rect", [62, 78, 72, 90], "dark gray"), ("legs", "rect", [88, 78, 98, 90], "dark gray"),
         ("feet", "rect", [58, 89, 75, 95], "red"), ("feet", "rect", [85, 89, 102, 95], "red")]

DOG = SKY + SUN + [
    ("tail", "polygon", [106, 60, 122, 38, 128, 41, 114, 68], "white"),
    ("fur", "rect", [58, 74, 66, 94], "white"), ("fur", "rect", [70, 76, 77, 94], "white"),
    ("fur", "rect", [92, 76, 99, 94], "white"), ("fur", "rect", [103, 74, 111, 94], "white"),
    ("fur", "polygon", oval(85, 67, 28, 15), "white"), ("patch", "polygon", oval(94, 62, 11, 7), "brown"),
    ("fur", "polygon", [50, 50, 68, 46, 74, 66, 60, 70], "white"),
    ("collar", "polygon", [50, 56, 69, 51, 71, 56, 53, 61], "red"), ("tag", "circle", [56, 62, 2.4], "gold"),
    ("fur", "circle", [54, 38, 16], "white"), ("fur", "polygon", oval(38, 44, 11, 7.5), "white"),
    ("ears", "polygon", [56, 24, 68, 24, 75, 48, 66, 54, 60, 40], "brown"),
    ("nose", "circle", [29, 41, 3.2], "black"), ("eye", "circle", [46, 35, 2.6], "black"),
    ("mouth", "line", [31, 48, 38, 49.5, 45, 47], "black"), ("tongue", "polygon", [35, 50, 41, 50, 39, 58], "pink")]

FLOWER = SKY + SUN + [
    ("stem", "polygon", [78.5, 40, 81.5, 40, 82, 92, 78, 92], "green"),
    ("leaves", "polygon", [80, 80, 66, 76, 54, 64, 70, 66], "green"), ("leaves", "polygon", [80, 74, 94, 70, 106, 58, 90, 60], "green"),
    *[("petals", "circle", [round(80 + 14.5 * math.cos(a * math.pi / 4), 1), round(33 + 14.5 * math.sin(a * math.pi / 4), 1), 8.2], "pink")
      for a in range(8)],
    ("middle", "circle", [80, 33, 9], "gold"), ("middle dots", "circle", [77, 31, 1.3], "brown"),
    ("middle dots", "circle", [83, 31, 1.3], "brown"), ("middle dots", "circle", [80, 36.5, 1.3], "brown")]

PERSON = SKY + SUN + [
    ("arms", "polygon", [66, 38, 52, 60, 57, 63, 70, 48], "red"), ("arms", "polygon", [94, 38, 108, 60, 103, 63, 90, 48], "red"),
    ("hands", "circle", [54, 63, 3.6], "cream"), ("hands", "circle", [106, 63, 3.6], "cream"),
    ("trousers", "polygon", [68, 64, 92, 64, 94, 91, 83, 91, 80, 72, 77, 91, 66, 91], "blue"),
    ("shoes", "polygon", oval(70, 93, 7.5, 3), "black"), ("shoes", "polygon", oval(90, 93, 7.5, 3), "black"),
    ("neck", "rect", [76, 30, 84, 37], "cream"), ("shirt", "polygon", [66, 37, 76, 35, 84, 35, 94, 37, 92, 66, 68, 66], "red"),
    ("belt", "rect", [68, 63, 92, 66.5], "brown"), ("buckle", "rect", [77.5, 62.5, 82.5, 67], "gold"),
    ("hair", "circle", [80, 18, 13], "brown"), ("face", "circle", [80, 21, 11], "cream"),
    ("eyes", "circle", [76, 19, 1.5], "black"), ("eyes", "circle", [84, 19, 1.5], "black"),
    ("smile", "line", [75, 25, 78, 27.5, 82, 27.5, 85, 25], "red")]

ROCKET = [("space", "rect", [0, 0, 160, 100], "black"), ("moon", "circle", [136, 20, 11], "gray"),
          ("craters", "circle", [132, 17, 2.4], "dark gray"), ("craters", "circle", [139, 24, 3], "dark gray"),
          *[("stars", "circle", [x, y, 1.1], "yellow") for x, y in ((14, 14), (34, 40), (22, 72), (48, 14), (110, 10), (124, 52), (148, 70), (108, 88), (44, 90))],
          ("fins", "polygon", [68, 52, 52, 74, 54, 82, 69, 72], "red"), ("fins", "polygon", [92, 52, 108, 74, 106, 82, 91, 72], "red"),
          ("flame", "polygon", [70, 73, 90, 73, 86, 86, 80, 98, 74, 86], "orange"), ("flame core", "polygon", [75, 73, 85, 73, 80, 88], "yellow"),
          ("body", "polygon", [70, 28, 90, 28, 94, 50, 91, 72, 69, 72, 66, 50], "white"),
          ("nose", "polygon", [70, 28, 74, 16, 80, 6, 86, 16, 90, 28], "red"), ("engine", "rect", [70, 71, 90, 75], "dark gray"),
          ("window frame", "circle", [80, 42, 8], "blue gray"), ("window", "circle", [80, 42, 5.6], "light blue"),
          ("stripe", "rect", [67.5, 58, 92.5, 62], "red")]

CHRISTMAS = [("night", "rect", [0, 0, 160, 84], "blue"), ("snow", "rect", [0, 82, 160, 100], "white"),
             *[("snowflakes", "circle", [x, y, 1.3], "white") for x, y in ((12, 12), (30, 34), (18, 60), (44, 14), (118, 12), (138, 30), (126, 56), (150, 66), (150, 10), (40, 52))],
             ("trunk", "rect", [75, 80, 85, 91], "brown"),
             ("branches", "polygon", [80, 42, 42, 82, 118, 82], "green"), ("branches", "polygon", [80, 26, 50, 60, 110, 60], "green"),
             ("branches", "polygon", [80, 10, 59, 38, 101, 38], "green"), ("star", "polygon", star(80, 10, 8), "yellow"),
             ("red balls", "circle", [72, 32, 2.6], "red"), ("gold balls", "circle", [87, 34, 2.6], "gold"),
             ("gold balls", "circle", [64, 54, 2.6], "gold"), ("blue balls", "circle", [80, 49, 2.6], "light blue"),
             ("red balls", "circle", [96, 55, 2.6], "red"), ("blue balls", "circle", [56, 76, 2.6], "light blue"),
             ("red balls", "circle", [73, 70, 2.6], "red"), ("purple balls", "circle", [90, 72, 2.6], "purple"),
             ("gold balls", "circle", [106, 77, 2.6], "gold"),
             ("red gift", "rect", [44, 82, 62, 95], "red"), ("ribbon", "line", [53, 82, 53, 95], "gold"), ("ribbon", "line", [44, 88, 62, 88], "gold"),
             ("purple gift", "rect", [98, 84, 114, 95], "purple"), ("ribbon", "line", [106, 84, 106, 95], "gold"), ("ribbon", "line", [98, 89, 114, 89], "gold")]

SNOWMAN = [("sky", "rect", [0, 0, 160, 84], "light blue"), ("snow", "rect", [0, 82, 160, 100], "white"),
           *[("snowflakes", "circle", [x, y, 1.3], "white") for x, y in ((14, 16), (32, 44), (20, 68), (46, 12), (116, 14), (136, 38), (124, 62), (148, 14))],
           ("arms", "line", [66, 46, 46, 34], "brown"), ("arms", "line", [52, 37.5, 48, 29], "brown"),
           ("arms", "line", [94, 46, 114, 34], "brown"), ("arms", "line", [108, 37.5, 112, 29], "brown"),
           ("body", "circle", [80, 76, 19], "white"), ("body", "circle", [80, 48, 14.5], "white"), ("head", "circle", [80, 26, 11], "white"),
           ("hat", "rect", [70.5, 4, 89.5, 17], "black"), ("hat band", "rect", [70.5, 12, 89.5, 15], "red"), ("hat", "rect", [65, 15.5, 95, 18.5], "black"),
           ("eyes", "circle", [76, 23.5, 1.5], "black"), ("eyes", "circle", [84, 23.5, 1.5], "black"),
           ("carrot", "polygon", [80, 26, 96, 29.5, 80, 30], "orange"),
           ("scarf", "polygon", [70, 34, 90, 34, 91, 39.5, 69, 39.5], "red"), ("scarf", "polygon", [84, 39, 90, 39, 93, 52, 87, 52], "red"),
           *[("buttons", "circle", [79, y, 1.5], "black") for y in (46, 53, 68, 77)]]

CAMP = SKY + SUN + tree(20, 84, 0.9) + tree(148, 82, 0.7) + [
    ("flagpole", "rect", [79, 6, 80.5, 28], "brown"), ("flag", "polygon", [80.5, 6, 98, 11, 80.5, 16], "purple"),
    ("tent", "polygon", [36, 86, 80, 24, 124, 86], "red"),
    *[("tent stripes", "polygon", v, "cream") for v in ([80, 24, 48, 86, 60, 86], [80, 24, 100, 86, 112, 86])],
    ("entrance", "polygon", [80, 42, 68, 86, 92, 86], "black"), ("entrance flap", "polygon", [80, 42, 92, 86, 98, 86], "gold"),
    ("logs", "polygon", [120, 95, 122, 92, 146, 97, 145, 99], "brown"), ("logs", "polygon", [146, 95, 144, 92, 120, 97, 121, 99], "brown"),
    ("fire", "polygon", [124, 94, 126, 82, 130, 87, 133, 74, 137, 86, 140, 81, 142, 94], "orange"),
    ("flame", "polygon", [129, 94, 131, 88, 133, 83, 136, 90, 138, 94], "yellow")]

SHIELD = [("background", "rect", [0, 0, 160, 100], "blue gray"),
          ("edge", "polygon", [42, 8, 118, 8, 118, 44, 110, 66, 98, 82, 80, 96, 62, 82, 50, 66, 42, 44], "gold"),
          ("left half", "polygon", [46, 12, 81, 12, 81, 91, 65, 79, 54, 64, 46, 43], "red"),
          ("right half", "polygon", [80, 12, 114, 12, 114, 43, 106, 64, 95, 79, 80, 91], "blue"),
          ("star", "polygon", star(80, 26, 9), "gold"),
          *[("letters", "polygon", v, "white") for v in (
              [55, 40, 59, 40, 59, 57, 68, 57, 68, 61, 55, 61], [73, 40, 88, 40, 88, 44, 77, 44, 77, 48, 85, 48, 85, 52, 77, 52, 77, 61, 73, 61],
              [92, 40, 96, 40, 96, 57, 105, 57, 105, 61, 92, 61])],
          ("sword", "polygon", [78.5, 66, 81.5, 66, 81.5, 80, 80, 85, 78.5, 80], "gray"), ("sword guard", "rect", [74, 66, 86, 68.5], "gold")]

CROWN = [("background", "rect", [0, 0, 160, 100], "purple"), ("cushion", "polygon", oval(80, 86, 52, 10), "dark red"),
         ("crown", "polygon", [44, 72, 36, 30, 58, 50, 80, 20, 102, 50, 124, 30, 116, 72], "gold"),
         ("band", "rect", [44, 70, 116, 81], "orange"),
         ("rubies", "circle", [36, 28, 4.5], "red"), ("rubies", "circle", [80, 18, 5], "red"), ("rubies", "circle", [124, 28, 4.5], "red"),
         ("sapphires", "circle", [58, 75.5, 3.4], "blue"), ("rubies", "circle", [80, 75.5, 3.8], "red"), ("sapphires", "circle", [102, 75.5, 3.4], "blue"),
         ("shine", "line", [48, 64, 43, 42], "white")]

HEART = [("background", "rect", [0, 0, 160, 100], "cream"),
         ("heart", "circle", [62, 36, 20], "red"), ("heart", "circle", [98, 36, 20], "red"),
         ("heart", "polygon", [43.5, 44, 62, 34, 80, 30, 98, 34, 116.5, 44, 100, 70, 80, 92, 60, 70], "red"),
         ("shine", "polygon", oval(54, 30, 6, 4), "white")]

MOUNTAINS = [("sky", "rect", [0, 0, 160, 72], "sky blue"), *SUN,
             ("far mountains", "polygon", [0, 60, 24, 32, 46, 58, 78, 22, 112, 60, 134, 38, 160, 62, 160, 76, 0, 76], "lavender"),
             ("mountains", "polygon", [10, 76, 52, 14, 94, 76], "blue gray"), ("snow", "polygon", [52, 14, 40, 32, 46, 29, 51, 35, 57, 29, 64, 32], "white"),
             ("mountains", "polygon", [76, 76, 112, 28, 150, 76], "dark gray"), ("snow", "polygon", [112, 28, 101, 43, 107, 40, 112, 46, 117, 40, 123, 42], "white"),
             ("meadow", "rect", [0, 72, 160, 100], "lime"), ("river", "polygon", [84, 72, 92, 72, 98, 82, 84, 90, 96, 100, 66, 100, 72, 88, 88, 80], "light blue"),
             *tree(20, 92, 0.8), *tree(44, 88, 0.6), *tree(132, 94, 0.85)]

LIBRARY = [(("dragon", "drak"), DRAGON), (("knight", "rytir"), KNIGHT), (("castle", "hrad", "zamek"), CASTLE),
           (("house", "home", "dum", "domek", "barak", "chalup"), HOUSE), (("cat", "kitten", "kock", "kocour", "kote"), CAT),
           (("car", "auto", "autic"), CAR), (("sword", "mec"), SWORD),
           (("tree", "strom"), TREE), (("pirate", "ship", "boat", "lod", "lodi", "lodk", "pirat"), SHIP), (("robot",), ROBOT),
           (("dog", "puppy", "pes", "psa", "pejsk", "pejsek", "stene"), DOG),
           (("flower", "rose", "kvet", "kytk", "kytic", "ruze", "ruzi"), FLOWER), (("rocket", "spaceship", "raket"), ROCKET),
           (("snowman", "snehul"), SNOWMAN), (("tent", "camp", "stan", "tabor"), CAMP),
           (("shield", "stit", "emblem", "logo", "znak", "erb"), SHIELD), (("crown", "korun"), CROWN), (("heart", "srdc", "srdic"), HEART),
           (("mountain", "landscape", "hora", "hory", "horu", "krajin"), MOUNTAINS),
           (("person", "human", "man", "woman", "boy", "girl", "clovek", "cloveka", "postav", "muz", "zena", "zenu"), PERSON)]
# Short words must match whole, so "carrot" is not a car and "ruzovy" (pink) is not a rose.
EXACT = {"cat", "car", "auto", "mec", "dum", "drak", "home", "lod", "dog", "pes", "psa", "rose", "ruze", "ruzi", "stan", "tent", "logo", "znak",
         "erb", "hora", "hory", "horu", "man", "boy", "girl", "muz", "zena", "zenu"}


def find(subject):
    """The ready-made picture for a request, or None. The first known thing the user names decides."""
    words = fold(subject).replace(",", " ").replace(".", " ").split()
    found = next((picture for word in words for keys, picture in LIBRARY
                  if any(word == k or (k not in EXACT and word.startswith(k)) for k in keys)), None)
    if found in (None, TREE) and any(w.startswith(("christmas", "xmas", "vanoc")) for w in words):
        found = CHRISTMAS
    return [dict(part=p, shape=s, numbers=list(n), color=c) for p, s, n, c in found] if found else None
