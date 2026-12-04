"""Monta o vídeo final (1080 × 1920) a partir dos quadros gravados por gravar.mjs e tira os prints do README."""
import json
import subprocess
import textwrap
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SAIDA = AQUI / 'demo_cardioia_mobile.mp4'
PRINTS = AQUI / 'prints'
PRINTS.mkdir(exist_ok=True)
FONTE = 'C\\:/Windows/Fonts/segoeui.ttf'
FONTE_NEGRITO = 'C\\:/Windows/Fonts/segoeuib.ttf'

legendas = json.loads((AQUI / 'legendas.json').read_text(encoding='utf-8'))
filtros = ['scale=-2:1500', 'pad=1080:1920:(ow-iw)/2:330:color=0x0a0a0a',
           f"drawtext=fontfile='{FONTE_NEGRITO}':text='CardioIA Mobile · Fase 4 · Ir Além 2':"
           "fontcolor=0x3b82f6:fontsize=40:x=(w-tw)/2:y=40"]
for i, item in enumerate(legendas):
    arquivo = AQUI / f'legenda_{i}.txt'
    # write_bytes: no Windows o write_text troca \n por \r\n, e o drawtext conta o \r como outra linha
    arquivo.write_bytes('\n'.join(textwrap.wrap(item['texto'], 40)).encode('utf-8'))
    filtros.append(f"drawtext=fontfile='{FONTE}':textfile='{arquivo.name}':fontcolor=white:fontsize=42:"
                   f"line_spacing=10:x=(w-tw)/2:y=120:enable='between(t,{item['inicio']:.2f},{item['fim']:.2f})'")
filtros.append(f"drawtext=fontfile='{FONTE}':text='Marcello De Paoli Sobrinho (RM 567562) · Victor Henrique de Almeida (RM 657469)':"
               "fontcolor=0x9ca3af:fontsize=28:x=(w-tw)/2:y=1858")

subprocess.run(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-threads', '2',
                '-f', 'concat', '-i', 'quadros/lista.txt', '-vf', ','.join(filtros),
                '-r', '30', '-c:v', 'libx264', '-crf', '23', '-preset', 'medium', '-pix_fmt', 'yuv420p',
                '-movflags', '+faststart', str(SAIDA)], cwd=AQUI, check=True)
for arquivo in AQUI.glob('legenda_*.txt'):
    arquivo.unlink()

# prints do README: tela inicial, resultado com pneumonia, mapa de calor, resultado normal
for nome, segundo in [('mobile_inicio', 3), ('mobile_pneumonia', 18), ('mobile_mapa', 26), ('mobile_normal', 38)]:
    subprocess.run(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-f', 'concat', '-i', 'quadros/lista.txt',
                    '-ss', str(segundo), '-frames:v', '1', '-vf', 'scale=390:-2', str(PRINTS / f'{nome}.png')],
                   cwd=AQUI, check=True)

duracao = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(SAIDA)],
                         capture_output=True, text=True, check=True).stdout.strip()
print(f'vídeo: {SAIDA.name} | {float(duracao):.1f} s | {SAIDA.stat().st_size // 1024} KB')
