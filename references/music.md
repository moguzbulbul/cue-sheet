# Other sounds and real music

The built-in sounds and the generated score cover most films. These two projects go further. Both are by [Leon Lin](https://github.com/Leonxlnx) under the MIT licence. They are installed from their own address at a fixed version, and none of their code is in this skill. Ask the user before installing.

## earshot, for different UI sounds

[earshot](https://github.com/Leonxlnx/earshot) renders sound effects from words. Its README says that what it renders is free for any use, with no credit needed.

```sh
python3 -m pip install "earshot @ git+https://github.com/Leonxlnx/earshot@v1.0.0"     # the name on PyPI is another project
python3 <S>/scripts/earshot_samples.py silent.cues.json samples --ask open="a small wooden drawer opening, soft"
python3 <S>/scripts/sound.py silent.mp4 silent.cues.json film.mp4 --samples samples
```

One file per cue type. Any WAV, OGG, MP3 or FLAC files named that way work too, for example from [Kenney's Interface Sounds](https://kenney.nl/assets/interface-sounds) or [SFX Kit by Wyzowl](https://github.com/wyzowl/sfx-kit), both CC0. The level of each sound stays the same, only its character changes. Mix at most two families in one film.

## Cinetic, for licensed music and larger films

[Cinetic](https://github.com/Leonxlnx/cinetic) is a motion design skill with an offline catalogue of licensed music.

```sh
git clone --depth 1 --branch v3.0.0 https://github.com/Leonxlnx/cinetic
python3 cinetic/skills/cinetic-studio/scripts/sound.py suggest music --prefer "soft electric piano calm" --shortlist 3
```

Each result gives the title, artist, licence, source page and credit line. Then:

1. Open the source page and read the current licence. The catalogue is a starting point, not a permission.
2. Suggest two or three tracks and let the user listen and choose.
3. Download the track from its own page and mix it in with the credit:

```sh
python3 <S>/scripts/sound.py silent.mp4 silent.cues.json film.mp4 --music track.mp3 --offset 12.4 \
  --credit "'Title' by Artist, CC BY 4.0, https://…, excerpt, mixed with sound effects"
```

The credit is saved as `film.credits.txt`. With CC BY it belongs in the post or video description. Share the finished film, not the music file.

For a launch film with several scenes, use Cinetic Studio itself and come back here for the interface shots. The older `cinetic` skill in the same repository is built on Remotion, which is free for individuals and for companies of up to three people and [needs a paid licence above that](https://github.com/remotion-dev/remotion/blob/main/LICENSE.md). `cinetic-studio` does not use it.

## Licences at a glance

| licence | in a published film | note |
| --- | --- | --- |
| CC0, public domain | yes | keep a note of the source anyway |
| CC BY | yes | credit is required |
| CC BY-NC | not for client or company work | |
| CC BY-ND | no | cutting it to picture is a change |
| All rights reserved, or nothing stated | no | ask the artist |
