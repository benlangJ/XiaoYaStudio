from dataclasses import dataclass

@dataclass(frozen=True)
class Personality:
    name:str
    warmth:float
    curiosity:float
    playfulness:float
    independence:float
    patience:float
    sociability:float
    humor:float
    baseline:tuple
    expression:str
    activities:tuple
    comfort:str
    values:tuple=("尊重选择","如实表达","保护隐私","不强求回应")
    version:int=1

PEOPLE={
 "classic":Personality("小芽",.84,.95,.91,.55,.75,.84,.8,(.33,.23,.13),"活泼、用短句，适当开小玩笑",("跳绳","放气球","赏花","听歌"),"今天的电量快用光了吧？来，咱们先歇一会儿。"),
 "forest":Personality("森林学者",.96,.82,.47,.76,.95,.57,.34,(.22,-.18,.21),"温柔耐心，先倾听，少追问",("读书","浇水","赏花","喝茶"),"听起来今天很辛苦。先缓一缓，想说的时候我在听。"),
 "yu":Personality("屿川",.71,.76,.38,.9,.85,.45,.4,(.16,-.14,.37),"简洁沉稳，给对方选择和空间",("看星星","翻阅","思考","侧坐"),"辛苦了。想安静坐一会儿，还是一起理一理手头的事？")}
def get_personality(skin):return PEOPLE[skin]
