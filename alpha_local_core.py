"""Small from-scratch offline neural classifier for ALPHA CORE.
This is a compact intent model, not a general-purpose language model.
Uses only Python's standard library and trains its own weights.
"""
import json, math, random, re
from pathlib import Path

CORE_VERSION = "ALPHA LOCAL NEURAL CORE 1.0"
DEFAULT_WEIGHTS = Path(__file__).with_name("alpha_core_weights.json")
TRAINING_DATA = {
 "greeting": ["سلام","درود","سلام علیکم","صبح بخیر","شب بخیر","سلام خوبی","وقت بخیر","حالت چطوره","سلام به تو","خوش آمدی"],
 "identity": ["تو کی هستی","اسمت چیه","نام تو چیست","خودت را معرفی کن","چه هوش مصنوعی هستی","سازنده تو کیست","نسخه چندی","اسم هسته تو چیست","درباره خودت بگو","تو آلفا هستی"],
 "status": ["وضعیت","وضعیت موتور","آیا آنلاین هستی","آیا آفلاین کار می کنی","هسته فعاله","وضعیت حافظه","سیستم آماده است","موتور چطور کار می کند","الان در چه حالتی هستی","وضعیت آلفا را بگو"],
 "memory": ["حافظه","یادداشت ها","یادداشت های من","چه چیزهایی ذخیره کردم","یادداشت ذخیره شده را نشان بده","حافظه را باز کن","چیزی در حافظه هست","یادداشت قبلی من چیست"],
 "thanks": ["ممنون","متشکرم","مرسی","سپاسگزارم","خیلی لطف کردی","دستت درد نکند","تشکر","سپاس"],
 "help": ["کمک","چه کارهایی بلدی","راهنمایی کن","قابلیت های تو چیست","چطور از تو استفاده کنم","دستورها چیست","چه امکاناتی داری"],
}
RESPONSES = {
 "greeting": "سلام. من ALPHA AI هستم و هسته محلی من فعال است.",
 "identity": "من ALPHA AI 6.1 هستم؛ ساخته‌شده توسط محمدامین و مجهز به هسته عصبی محلی ALPHA CORE. این هسته کوچک و اختصاصی است و مدل زبانی بزرگ نیست.",
 "status": "هسته عصبی محلی فعال است. پاسخ‌گویی عمومی من در حالت آفلاین محدود به توانایی‌های آموزش‌دیده این هسته است.",
 "memory": "برای دیدن یادداشت‌های ذخیره‌شده، دستور «حافظه» را بفرست.",
 "thanks": "خواهش می‌کنم.",
 "help": "فعلاً می‌توانم به پیام‌های ساده درباره احوال‌پرسی، هویت، وضعیت، حافظه و راهنمایی اولیه پاسخ بدهم. برای ذخیره یادداشت بنویس: یادداشت متن شما",
}
UNKNOWN_REPLY = "این پیام خارج از دامنه آموزش فعلی هسته عصبی محلی ALPHA است. برای پاسخ عمومی پیشرفته‌تر، به داده آموزشی بیشتر و توسعه مدل نیاز داریم."

def tokenize(text):
    return re.findall(r"[a-z0-9_]+|[\u0600-\u06ff]+", text.lower())

def build_vocabulary(data=TRAINING_DATA):
    words=set()
    for examples in data.values():
        for sentence in examples: words.update(tokenize(sentence))
    return sorted(words)

def _features(sentence, vocabulary):
    tokens=set(tokenize(sentence))
    return [float(word in tokens) for word in vocabulary]

def _softmax(values):
    peak=max(values)
    exps=[math.exp(max(-60.0, value-peak)) for value in values]
    total=sum(exps) or 1.0
    return [value/total for value in exps]

class LocalNeuralCore:
    def __init__(self, vocabulary, labels, weights_in, weights_out, bias_hidden, bias_out):
        self.vocabulary=vocabulary; self.labels=labels
        self.weights_in=weights_in; self.weights_out=weights_out
        self.bias_hidden=bias_hidden; self.bias_out=bias_out

    @classmethod
    def train(cls, data=TRAINING_DATA, hidden_size=18, epochs=700, learning_rate=0.12, seed=61):
        labels=sorted(data); vocabulary=build_vocabulary(data)
        if not vocabulary or not labels: raise ValueError("training data must not be empty")
        rng=random.Random(seed)
        samples=[(_features(sentence,vocabulary),labels.index(label))
                 for label,examples in data.items() for sentence in examples]
        ni, no=len(vocabulary),len(labels)
        w1=[[rng.uniform(-0.15,0.15) for _ in range(ni)] for _ in range(hidden_size)]
        b1=[0.0]*hidden_size
        w2=[[rng.uniform(-0.15,0.15) for _ in range(hidden_size)] for _ in range(no)]
        b2=[0.0]*no
        for _ in range(max(1,int(epochs))):
            rng.shuffle(samples)
            for x,target in samples:
                h=[math.tanh(sum(w*v for w,v in zip(row,x))+bias) for row,bias in zip(w1,b1)]
                p=_softmax([sum(w*v for w,v in zip(row,h))+bias for row,bias in zip(w2,b2)])
                go=p[:]; go[target]-=1.0
                gh=[(1-h[j]*h[j])*sum(go[k]*w2[k][j] for k in range(no)) for j in range(hidden_size)]
                for k in range(no):
                    for j in range(hidden_size): w2[k][j]-=learning_rate*go[k]*h[j]
                    b2[k]-=learning_rate*go[k]
                for j in range(hidden_size):
                    for i in range(ni): w1[j][i]-=learning_rate*gh[j]*x[i]
                    b1[j]-=learning_rate*gh[j]
        return cls(vocabulary,labels,w1,w2,b1,b2)

    def predict(self, sentence):
        x=_features(sentence,self.vocabulary)
        h=[math.tanh(sum(w*v for w,v in zip(row,x))+bias) for row,bias in zip(self.weights_in,self.bias_hidden)]
        p=_softmax([sum(w*v for w,v in zip(row,h))+bias for row,bias in zip(self.weights_out,self.bias_out)])
        best=max(range(len(p)),key=p.__getitem__)
        return self.labels[best],p[best]

    def reply(self,sentence):
        label,confidence=self.predict(sentence)
        return RESPONSES.get(label,UNKNOWN_REPLY) if confidence>=0.58 else UNKNOWN_REPLY

    def save(self,path=DEFAULT_WEIGHTS):
        payload={"version":CORE_VERSION,"vocabulary":self.vocabulary,"labels":self.labels,
                 "weights_in":self.weights_in,"weights_out":self.weights_out,
                 "bias_hidden":self.bias_hidden,"bias_out":self.bias_out}
        Path(path).write_text(json.dumps(payload,ensure_ascii=False),encoding="utf-8")

    @classmethod
    def load(cls,path=DEFAULT_WEIGHTS):
        payload=json.loads(Path(path).read_text(encoding="utf-8"))
        if payload.get("version")!=CORE_VERSION: raise ValueError("unsupported weights version")
        return cls(payload["vocabulary"],payload["labels"],payload["weights_in"],
                   payload["weights_out"],payload["bias_hidden"],payload["bias_out"])

def load_or_train(path=DEFAULT_WEIGHTS):
    try: return LocalNeuralCore.load(path)
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError):
        model=LocalNeuralCore.train(); model.save(path); return model
