# Training Droplet's assistant (the SLM)

This folder turns Qwen3.5 into **droplet-slm**, the model behind the Ask Droplet chat.
The backend already talks to it through `SLM_BASE_URL` and `SLM_MODEL` in `backend\.env`.
Until it is trained, the chat uses the plain `qwen3.5:2b`.

| File | What it does | Where it runs |
|---|---|---|
| `slm_data.py` | Drafts examples with Groq, collects failed runs, checks everything, writes `train.jsonl` and `val.jsonl` | Laptop |
| `check_gpu.py` | Says whether the PC is ready to train | Lab PC |
| `finetune_slm.py` | Trains the 2B or 4B and saves the adapter and a `.gguf` | Lab PC or Kaggle |
| `evaluate_slm.py` | Scores base 2B, tuned 2B and tuned 4B on the 50 kept-back examples | Laptop |
| `Modelfile` | Loads the `.gguf` into Ollama as droplet-slm | Server |
| `data/` | The dataset (see below) | |

## The plan in one table

| Day | What | Done when |
|---|---|---|
| Mon 28 Dec | Steps 1 to 3: set up, start drafting, write gold examples | Drafting running, 50+ gold |
| Tue 29 Dec | Steps 3 to 5: break workflows, explain failures, check drafts, draft again | About 800 lines in total |
| Wed 30 Dec (lab) | Step 6: freeze the dataset, then step 7: train the **2B** | `out\slm-2b` copied off the PC |
| Thu 31 Dec (lab) | Step 7: train the **4B** | `out\slm-4b` copied off the PC |
| Fri 1 Jan | Step 8: evaluate the three models | Score table for the report |
| Sat 2 Jan | Step 9: serve the winner as droplet-slm | The chat answers with it |

Drafting started later than the first plan, so expect about **800 examples**, not 1,000.
That is still enough. Volume isn't what limits the total: checking drafts is, at about 100 an hour.

## The dataset

Each example is one line of JSON that you can read and edit:

```json
{"source": "gold", "page": "Editor", "question": "How do I post in Slack?", "answer": "1. Connect Slack on the Apps page.\n2. ..."}
```

- `page` (optional): where the user is, such as `Home`, `Your workflows`, `Editor`, `Run history` or `Connected apps`.
- `passages` (optional): help sections shown to the model, as a list. Drafts have them, so the model learns to use the help it is given.
- `source`: `gold`, `refusal`, `draft:...` or `run:...`. Mark an example that politely declines as `refusal`.

`slm_data.py build` turns each line into the exact chat the assistant sees when it answers.
It uses the same system prompt as `backend\app\api\assistant.py`, so training and real use always match.

| File in `data\` | What | How many |
|---|---|---|
| `gold.jsonl` | Written by you. It has 5 to start you off | 100 |
| `test.jsonl` | Written by you, **never trained on**: it is the exam | 50 |
| `failures.jsonl` | Your real failed runs, with your explanation | 100 to 150 |
| `checked.jsonl` | Drafts you have read and fixed | 400 to 500 |
| `refusals.jsonl` | "I can only help with Droplet" answers, checked | 100 |
| `drafts.jsonl`, `failures_todo.jsonl` | Waiting for you. Not committed | |
| `train.jsonl`, `val.jsonl` | Written by `build`. Not committed | |

A good answer: plain words, at most 6 short steps or sentences, bold for button and step names
exactly as Droplet shows them, no code, no error codes, and never a button that doesn't exist.

## Step 1. Set up the laptop (once)

```powershell
cd C:\Users\Dell\Documents\GitHub\Droplet\backend
venv\Scripts\activate
cd ..
python training\slm_data.py --help
```

`GROQ_API_KEY` must be in `backend\.env` (you have added it already).
Every `slm_data.py` and `evaluate_slm.py` command below runs from the repo folder with this venv active.

## Step 2. Draft examples from the help pages (runs by itself)

```powershell
python training\slm_data.py draft --per-section 4
python training\slm_data.py refusals --count 100
```

`draft` asks Groq's `gpt-oss-120b` for 4 examples from each of the 63 help sections, about 250 drafts.
Leave it running while you do step 3.
If Groq's daily limit stops it, run the same command the next day: it skips sections already drafted.
Both commands write to `data\drafts.jsonl`.

## Step 3. Write gold examples and the test set

Open `data\gold.jsonl` in VS Code and add lines like the 5 that are there.
Cover every app, every step type, the limits, and vague questions ("it's not working").
Include about 10 refusals.

Then write 50 more lines in `data\test.jsonl`, of the same mix. Never copy a test question into another file:
`build` drops any training line whose question is the same as one in the test set.

## Step 4. Failed runs

1. In Droplet, break workflows on purpose. For example: a wrong spreadsheet, a Slack channel Droplet isn't invited to, an empty required field, a disconnected app, an AI step with no Groq key, or more than 50 items in For each item. Run each one.
2. Collect them:

   ```powershell
   python training\slm_data.py failed-runs --days 14
   ```

   Each question uses the same words that **Explain this failure** sends on a failed run's page, so the model learns exactly what it will be asked.
3. Open `data\failures_todo.jsonl`. Replace each `WRITE THE ANSWER HERE` with what went wrong and how to fix it, in two or three sentences.
4. Move finished lines into `data\failures.jsonl`.

This reads every user's failed runs through the service key, so only run it on the project's own test accounts.

## Step 5. Check the drafts

Open `data\drafts.jsonl`. For each line, do one of three things:

- **Keep it:** move it to `checked.jsonl`. A refusal goes to `refusals.jsonl`.
- **Fix it:** edit the answer, then move it.
- **Delete it:** if it is wrong, vague, or names something Droplet doesn't have.

Aim for about 100 an hour.

## Step 6. Freeze the dataset (30 Dec, first thing)

```powershell
python training\slm_data.py build
git add training\data\*.jsonl
git commit -m "SLM dataset, frozen 30 Dec"
git push
```

`build` prints any broken line with its file and line number. Fix those and run it again.
It writes `data\train.jsonl` (90%) and `data\val.jsonl` (10%). Copy these two files to the lab PC, on a USB stick or from Drive.

## Step 7. Train (lab PC: 2B on 30 Dec, 4B on 31 Dec)

Once on the lab PC:

```powershell
cd C:\Droplet
git clone https://github.com/FYP-Diaries/droplet.git
cd droplet
python -m venv slm-venv
slm-venv\Scripts\activate
pip install torch --index-url https://download.pytorch.org/whl/cu124
pip install --upgrade unsloth unsloth_zoo
python training\check_gpu.py
```

Every line of `check_gpu.py` should say OK. Fix the first FAIL before going on.
On Windows, if Unsloth won't install, use WSL (Ubuntu) and run the same commands there, or use Kaggle.

Each training day:

```powershell
slm-venv\Scripts\activate
copy <USB>\train.jsonl training\data\
copy <USB>\val.jsonl training\data\
python training\finetune_slm.py --size 2b
```

The 2B takes about 45 minutes; the 4B (`--size 4b`) takes about 1.5 hours.
After each epoch it prints `eval_loss`. If it **goes up** in epoch 2, train again with `--epochs 1`.
At the end it answers one question it hasn't seen, as a quick look.
Copy the whole `training\out\slm-2b` (or `slm-4b`) folder off the PC before you leave.

**If the lab is closed: Kaggle (free GPU).**

1. On kaggle.com, open **Create**, then **New Notebook**. Under **Settings**, set **Accelerator** to **GPU T4 x2** and turn **Internet** on.
2. Use **Add Input** to upload `train.jsonl` and `val.jsonl` as a dataset named `droplet-slm`.
3. In the first cell, run `!pip install --upgrade unsloth unsloth_zoo`.
4. Paste `finetune_slm.py` into the second cell, set `SIZE = "2b"` and run it. Each model takes about 30 minutes there.
5. Download `/kaggle/working/slm-2b` from the **Output** panel.

## Step 8. Evaluate (1 Jan)

Load each `.gguf` into Ollama on the laptop under its own name (see step 9 for how),
as `droplet-slm-2b` and `droplet-slm-4b`. Then:

```powershell
ollama pull qwen3.5:2b
python training\evaluate_slm.py --name base --model qwen3.5:2b
python training\evaluate_slm.py --name 2b   --model droplet-slm-2b
python training\evaluate_slm.py --name 4b   --model droplet-slm-4b
python training\evaluate_slm.py --compare
```

`--compare` prints one table for the report:

- **matches:** how much of the expected answer it covered;
- **code:** answers with code or JSON in them (should be 0);
- **unknown:** answers that name a button or step that doesn't exist;
- **in lane:** refusals it handled;
- the median time and length.

On the laptop's CPU, all three runs take about 2 hours.
For the human score, give the three `out\eval_*.csv` files to two teammates with the file names hidden. Ask them to fill in `helpfulness_1_5`.

**Pick the 4B** if it scores clearly better and the server has about 4 GB free for it. Otherwise pick the 2B.

## Step 9. Serve it as droplet-slm (2 Jan)

On the computer that runs the backend, with Ollama installed:

1. Copy the chosen `out\slm-...\gguf` folder there, into `training\out\`.
2. Edit the `FROM` line in `training\Modelfile` to point to that folder's `.gguf` file.
3. Run:

   ```powershell
   cd training
   ollama create droplet-slm -f Modelfile
   ollama run droplet-slm "How do I post in Slack?"
   ```

4. In `backend\.env`, set `SLM_MODEL=droplet-slm` (and `SLM_BASE_URL` if Ollama is on another machine). Restart the backend and ask the chat something.

**If Ollama won't load it.** Unsloth warns that some Qwen3.5 GGUF files don't load in Ollama yet. Use llama.cpp's server instead. It speaks the same API, so only `.env` changes:

```powershell
llama-server -m training\out\slm-2b\gguf\<file>.gguf --port 8080 --jinja -c 4096
```

Then set `SLM_BASE_URL=http://localhost:8080/v1` and `SLM_MODEL=droplet-slm`.
For step 8, add `--base-url http://localhost:8080/v1` to `evaluate_slm.py`.
Get llama.cpp from its GitHub releases page (`llama-...-bin-win-cpu-x64.zip`).

## When something goes wrong

| What you see | What to do |
|---|---|
| `Groq's limit for today is used up` | Run the same command tomorrow. It carries on where it stopped |
| `build` lists broken lines | Open the file at that line. Usually it's a missing comma or quote |
| `CUDA out of memory` | Close other programs and run `ollama stop` on all models. For the 4B, add `--epochs 1` or use Kaggle |
| The answers have `<think>` text | The template is wrong. Make sure you trained with this `finetune_slm.py` (thinking off) |
| The tuned model is worse than base | Check 20 random lines of `checked.jsonl` for wrong answers, then retrain with `--epochs 1` |