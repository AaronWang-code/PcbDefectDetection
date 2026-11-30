import warnings
from pathlib import Path
warnings.filterwarnings('ignore')
from ultralytics import RTDETR


if __name__ == '__main__':
    model = RTDETR('ultralytics/cfg/models/rt-detr/AKconv+WTconv.yaml')
    # model.load('') # loading pretrain weights
    model.train(data=str(Path(__file__).resolve().parent / 'dataset' / 'data.yaml'),
                cache=False,
                imgsz=640,
                epochs=200,
                batch=1,
                workers=4, 
                # device='0', 
                # resume='', # last.pt path
                project='runs/train',
                name='AKconv+WTconv',
                )
    



#ultralytics/cfg/models/rt-detr/rtdetr-fasternet.yaml

