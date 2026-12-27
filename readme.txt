SFX exe Pack: 
Extract pinball_3d_v5.dist.exe .

Run:
pinball_3d_v5.exe

Music: the audio folder holds six Ogg Vorbis songs, released into the public
domain (audio/LICENSE.txt, the Unlicense). Panda3D decodes ogg and wav by
itself, so no FFmpeg plug-in is needed; M opens the music menu, N the next
song, F5 rescans the folder.

Game code license is 'Unlicense'. All library included or other files retain their licenses or rights. 

Build command:
python -m nuitka --standalone --follow-imports pinball_3d_v5.py