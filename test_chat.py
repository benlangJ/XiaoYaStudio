import unittest
from chat import Chat


class ChatTest(unittest.TestCase):
    def test_new_phrases(self):
        model = Chat().model
        cases = {
            "你好啊": "问候", "你叫什么名字呀": "身份", "我今天特别开心": "开心",
            "我今天很不开心": "难过", "我今天不太高兴": "难过",
            "今天的天气怎么样": "天气", "能给我讲个笑话吗": "笑话",
            "最近有点累了": "休息", "北京在哪里": None, "量子力学是什么": None,
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(model.analyze(text)[0], expected)

    def test_memory(self):
        bot = Chat()
        bot.reply("我叫小林")
        self.assertIn("小林", bot.reply("我叫什么？")[0])
        self.assertNotEqual(bot.reply("讲个笑话")[0], bot.reply("再来一个")[0])
        self.assertNotIn("小林", Chat().reply("我叫什么")[0])


if __name__ == "__main__":
    unittest.main()
