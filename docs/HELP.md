This is the guide built into Video Stacker, where F1 opens it with a search box.

# Start here

## Get started

Video Stacker combines two videos into one MP4. **Stack** puts Video A above Video B, both playing at once. **Stitch** plays Video A, then Video B.

1. Drop two videos on the window. The first becomes Video A and the second Video B.
2. Under **Output**, choose **Stack** or **Stitch**. The drawing shows what the finished video will look like, with its size and length below.
3. Choose **Create video**. The new video is saved beside Video A, unless you choose another place.
4. When it is done, choose **Play** or **Show in folder**.

Your original videos are never changed.

More about each step: [Choose your videos](#choose-your-videos), [Stack](#stack-two-videos), [Stitch](#stitch-two-videos), and [Create and save](#create-and-save).

## Install and remove

Video Stacker runs on 64-bit Windows 10 or later. It comes in two forms, both on the [download page](https://github.com/dgoldwas/VideoStacker/releases/latest). They are the same app, with everything it needs included.

| | Setup | Portable zip |
| --- | --- | --- |
| **To run** | Run the file, then open Video Stacker from the WarmButter folder in the Start menu | Unzip it, then open VideoStacker.exe in the folder |
| **Updates** | Installs new versions itself | You download the new version |
| **Your settings** | Kept in your Windows profile | Kept in the app's own folder |

Windows may warn about an unrecognized app the first time, because Video Stacker is not code-signed. Choose **More info**, then **Run anyway**.

To remove the installed copy, open Windows Settings > Apps and uninstall Video Stacker. To remove a portable copy, delete its folder.

## Keyboard shortcuts

| Keys | What they do |
| --- | --- |
| F1 | Open this help |
| Ctrl+1 | Open Video A |
| Ctrl+2 | Open Video B |
| Ctrl+E | Swap A and B |
| Ctrl+S | Choose where to save |
| Ctrl+Enter | Create the video, or cancel while one is being made |
| Esc | Cancel the video being made |
| Ctrl+, | Preferences |
| Alt+F4 | Exit |

In this window, the Up and Down keys move between topics while you search. Esc clears the search, and then closes the window.

**Help → Keyboard shortcuts** shows the main window's keys in a small window.

# Frequently asked questions

## Videos and files

### Which videos can I use?

MP4, MOV, MKV, AVI, WEBM, M4V, WMV, MTS, M2TS, TS, MPG, and MPEG files can be dropped on the window. To try another kind, click a card and choose **All files** in the file window.

### Can I combine more than two videos?

Two at a time. Combine the first two, then use the result as Video A and the next one as Video B.

### Can I cut a video first?

No. Video Stacker always starts from the beginning of each video. With Stack, a longer video can be cut at the end to match the other one.

### What kind of file does it make?

An MP4 with H.264 video and AAC sound.

### Are my original videos changed?

No. Video Stacker only reads them, and won't let you save over them.

### Are my videos sent anywhere?

No. Everything is done on your PC. Video Stacker itself goes online only to look for updates on GitHub and to download one when you ask.

## Picture and sound

### Why are there black bars?

Videos keep their shape and are never stretched. With Stack, the narrower video has black at its sides, and a black band separates the two. With Stitch, a video that has a different shape from the frame gets bars. Choosing the other video's frame size, or a custom one, changes where they are.

### Why is the finished video silent?

With Stack, the sound comes from the video chosen under **Audio**. If that one says **No audio** on its card, the result has no sound. Choose the other video, or **Mix both**.

### Why does one half turn black before the end?

With Stack, the finished video is as long as the one chosen under **Length**. If the other one is shorter, its half turns black when it ends. Choose the shorter video's length to end there instead.

### Why is a stacked video a different size from my originals?

Stack resizes both videos to a similar size, so that neither one dominates. For example, two 1920 × 1080 videos make one of 1280 × 1472. The size is shown under the drawing before you start.

### Are subtitles kept?

No. Only the picture and the sound are kept. If a video has several sound tracks, the first one is used.

# Using Video Stacker

## The main window

The two cards on the left hold **Video A** and **Video B**, with a button between them that swaps them. The **Output** panel on the right has every choice about the finished video, with **Create video** at the bottom. If the window is short, the choices scroll.

The line at the bottom says what is going on, or what is still needed. When there is an update, a link appears there too.

The gear at the top right opens [Preferences](#preferences). The menus hold the same commands, with their keys.

Windows reopen where you left them.

## Choose your videos

Any of these works:

- Drop two videos anywhere on the window. They fill both cards. If they land the wrong way around, swap them.
- Drop one video on a card to put it there. Dropped anywhere else, it becomes Video A if there is none yet, and otherwise Video B.
- Click a card's picture, or choose **File → Open Video A** or **Open Video B**.

Each card shows a picture from the video, its name and folder, its size, its length, its frame rate, and whether it has audio. A new video replaces the one on the card.

To swap the two, choose the button between the cards, or **Edit → Swap A and B**.

To take a video off, choose the X on its card, or **Edit → Remove Video A** or **Remove Video B**. **Edit → Clear both** removes both and forgets any save name you chose. None of these deletes a file.

The videos can't be changed while a new one is being made.

## Stack two videos

Stack puts Video A at the top and Video B at the bottom, both playing at once, with a black band between them. Both are resized to a similar size and centered.

### Audio

Choose whose sound to keep: **Video A**, **Video B**, or **Mix both** to hear them together.

### Length

Choose which video sets the length: **Video A's** or **Video B's**. If the other one is longer, it is cut at that point. If it is shorter, its half stays black until the end. The line below the choice says which will happen.

## Stitch two videos

Stitch plays Video A, then Video B straight after it. Each keeps its own sound. A video without sound is silent for its part.

### Frame size

Both parts share one frame size: **Video A's**, **Video B's**, or **Custom**. For a custom size, type the width and height in pixels, from 2 to 8192. An odd number is changed to an even one next to it, which the video format needs.

Each clip keeps its shape, with black bars where it doesn't fill the frame. A stitched video always has 30 frames per second.

## Best quality or Faster

**Encoding** sets how the new video is made.

- **Best quality** takes longer.
- **Faster** uses an NVIDIA graphics card if your PC has one. It is then about 1.7 times as fast, with files about the same size. Without one, it uses a quicker setting that works on any PC.

If the graphics card can't do it, Video Stacker makes the video without it. You don't have to do anything.

## Create and save

**Save as** shows where the new video will go. At first that is beside Video A, with a name such as interview_stacked.mp4 or interview_stitched.mp4. If the name is taken, a number is added, so earlier results are kept.

To choose the name and folder yourself, choose **Change** there, or **File → Save as**. Your choice then stays until you choose another, use **Clear both**, or close the app. If there is already a file with that name, Video Stacker asks before replacing it. If the file window has just asked you about it, you are not asked again.

Choose **Create video** to start. The button becomes **Cancel**, and the progress is shown above it. Canceling leaves no unfinished file behind.

While a video is being made, it is in a temporary file in the same folder, with a name that starts with VideoStacker and ends in .partial.mp4. It gets its real name when it is finished. An older video you are replacing stays as it was until then, also if you cancel or something goes wrong. If the older video can't be replaced, for example because it is open in another program, the new one is saved beside it with a number added.

When it is done, **Play** opens the new video in your usual player, and **Show in folder** shows the file.

If you close Video Stacker while a video is being made, it asks first. Closing then stops the video, and nothing is saved.

## Preferences

Open Preferences with **Edit → Preferences**, or the gear at the top right.

- **Theme** is Light, Dark, or System, which follows Windows.
- **Accent** is the color of the main button and other highlights: Butter, Graphite, Sky, Mint, Rose, Violet, or Coral.

You see each choice at once. **OK** keeps it, and **Cancel** goes back to how it was.

Your choices in the Output panel are remembered too, apart from the save name. The videos themselves are not.

## Updates

Video Stacker looks for a new version shortly after it starts and every six hours. If there is one, a link such as **Update to 2027.01.15.1** appears at the bottom of the window. To look yourself, choose **Help → Check for Updates**.

**An installed copy** updates itself:

1. Choose **Download and install**. You can keep working while it downloads.
2. When it is ready, choose **Install now**, or **Later** to do it another time with **Help → Install update**.
3. Windows asks for permission. Video Stacker closes, installs the new version, and opens again. The videos you had chosen are not kept.

**A portable copy** can't update itself. Choose **Open download page**, download the new zip, and unzip it over the old folder. Your settings stay.

What changed in each version is under **Help → What's new**.

# If something goes wrong

## Messages and what to do

| Message | What to do |
| --- | --- |
| Couldn't read this video | The file may be damaged, or not a video. Check that it plays in another app, or choose another one. |
| Correct the custom size to continue | Type whole numbers from 2 to 8192 for the width and height. |
| Save the new video under a different name from its sources | The save name is the same as one of your videos. Choose **Change** and pick another. |
| The folder to save into no longer exists | It was moved, renamed, or deleted, or its drive was unplugged. Choose **Change** and pick another folder. |
| The disk is full | Free some space, or save to another drive. When you replace a video, there must be room for both until the new one is finished. |
| Windows didn't allow saving there | The folder may be protected. Choose **Change** and save to another folder. |
| One of the videos was moved or deleted | Put it back, or choose it again. |
| One of the videos is damaged or incomplete | Copy or download it again, then choose it again. |
| FFmpeg is missing, or FFprobe is missing | Part of Video Stacker is gone. Install it again, or unzip the portable copy again. |

## Common problems

### Create video is gray

Something is still needed. The line at the bottom of the window says what, such as **Choose two videos to begin**.

### Nothing happens when I drop a file

The file must be one of the kinds listed under [Videos and files](#videos-and-files). While a video is being made, nothing can be dropped.

### Making the video is slow

Long and large videos take time. Set **Encoding** to **Faster**.

### It couldn't check for updates

Check your internet connection and try again. If GitHub is limiting requests, wait an hour. You can also get the new version from the [download page](https://github.com/dgoldwas/VideoStacker/releases/latest).

### My settings or window places are not there

Another program may be holding Video Stacker's settings file. If a message about your settings appears at startup, close Video Stacker and open it again. Your settings file is left as it was, so they come back.

### The last update didn't install

Choose **Help → Check for Updates** and try again. When Windows asks for permission, choose **Yes**.

## Report a problem

Choose **Help → Report a problem**. Your browser opens a new report on GitHub, with your versions of Video Stacker and Windows and your processor type filled in. Describe what happened, then submit it there. You need a GitHub account, and anyone can read the report.

Nothing is sent until you submit it, and your videos and their names are not included.
