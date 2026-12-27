# CrossFit Games Analysis

I cleaned and joined four files of 2019 CrossFit Games data, covering 394 athletes from 114 countries, and turned them into summaries and an interactive dashboard. Along the way I found that every usable height in the data looks wrongly converted.

[View the project page](https://gambal2.github.io/crossfit-games-analysis/)

![CrossFit Games Analysis](CrossFit_Games_Analysis_Thumbnail.png)

## The project

Maven CrossFit is a fictional gym in Boston getting ready for the next CrossFit Games. I played the new hire who gets handed the public data from the 2019 Games and has to make it usable: collect it, clean it, and produce extracts the gym can analyze.

I did it in Python. pandas handles the cleaning, the joins and the summaries. The dashboard comes in two versions, a Dash app and a single HTML file that opens in any browser.

The heights were the surprise. A 5'10" athlete is stored as 1.55 m, because feet and inches seem to have been read as a decimal (5.10 feet). Every height that's physically possible fits that pattern. I can't undo it, since 5'1" and 5'10" both end up as 1.55 m, so treat the height averages as a rough guide. The weights look fine.

The average points need some care too. Athletes in the age groups averaged 55.6 points per workout and athletes in the open divisions averaged 8.9. That's mostly down to the cuts: the open field went from 273 athletes to 20, and everyone who was out scored zero from then on.

**Tools:** Python, pandas, Plotly, Dash, HTML, CSS, JavaScript

## Objectives, tasks and how I solved them

### Objective 1: Profile and QA the data

**Connect to the three Excel workbooks and the CSV file**<br>
I read every file exactly as stored before changing anything. The two athlete workbooks open with a title block and blank rows, so the field names sit on row 11 for the men and row 10 for the women. Namibia's country code is "NA", which pandas reads as a missing value unless you tell it not to.

**Remove empty rows and identify the field names**<br>
One small function handles all four files. It drops the blank rows, finds the row with the field names and makes it the header. Three country rows had a population but no name, so I removed them.

**Remove the duplicative rank field from the scores**<br>
I compared the columns instead of trusting their names. `rank` and `workoutrank` match on all 4,213 rows, so `workoutrank` went.

**Explore the data: which country do most athletes come from, and what is the age range?**<br>
The United States, with 123 of the 394 athletes. Canada is next with 23. Ages run from 17 to 63, and the median is 30.

![Athletes by country and by age](screenshots/02_objective_1_profile.png)

**What I found:** Nine heights are impossible (3 to 18 cm), and the rest look wrongly converted.

### Objective 2: Transform the data

**Combine the men's and women's tables**<br>
Both have the same 19 fields, so I stacked them: 203 men and 191 women. I also repaired 16 names with broken accents, so "HÃ¶gberg" reads "Högberg" again.

**Join to the country metadata, keeping only matches**<br>
An inner join drops any athlete whose country isn't in the metadata. All of them matched, so I still had 394.

**Join the scores to the athletes, keeping every score**<br>
I used a left join from the scores and counted the rows before and after. It was 4,213 both times, so nothing got lost or duplicated.

**Remove the athletes' competitor ID**<br>
The scores already have that ID, so I dropped the second copy.

![Row counts at each step of the join](screenshots/03_objective_2_transform.png)

**What I found:** The joined table holds up. I added up each athlete's points and compared them with their official score, and all 391 matched. The other three have no official score.

### Objective 3: Clean and summarize the data

**Create height in inches and weight in pounds**<br>
I used the exact definitions of the inch and the pound, because the final question asks for three decimals. The nine impossible heights are left blank.

**Turn the time field into minutes**<br>
This column mixes clock times, time caps like `CAP+6`, and counts of reps or pounds. Only the 1,101 real clock times became minutes. The rest stay blank so they can't skew an average.

**Summarize each division and save it as CSV**<br>
Each athlete shows up 7 to 12 times in the joined table, once per workout. I cut it to one row per athlete first. Otherwise the open men's division would have reported 1,728 men, when there were 144.

**Summarize each country and save it as Excel**<br>
The brief asks for "average points (lbs)". Points don't have a unit, so I read "(lbs)" as a typo. The average covers every workout, including the zeros after an athlete was cut.

![Averages by division and by country](screenshots/04_objective_3_summaries.png)

**What I found:** Countries that sent mostly age-group athletes look stronger than they are, because hardly anyone in those divisions got cut.

### Interactive dashboard

You can filter by gender, age group and country, and every card and chart updates. I ran 2,760 filter combinations through the HTML and Dash versions and the results matched.

![The dashboard with all athletes selected](screenshots/05_dashboard.png)

### Final question

**What is the average weight (lbs) of individuals in the Men (60+) division?**<br>
175.576 lbs. The 10 athletes average 79.64 kg.

## Files

- `crossfit_games_analysis.ipynb`: every task, with the code and results
- `index.html`: the project page
- `crossfit_dashboard.html`: the dashboard that opens in a browser
- `crossfit_dashboard.py`: the Dash version
- `division_summary.csv`, `country_summary.xlsx`: the two summaries from Objective 3
- `CrossFit_Games_Athletes_Men_2019.xlsx`, `CrossFit_Games_Athletes_Women_2019.xlsx`, `CrossFit_Games_Scores_2019.xlsx`, `Country_Metadata.csv`, `CrossFit_Data_Dictionary.csv`: the data
- `screenshots/`: images of the project page

## Run it yourself

1. Download this repository and keep the files in one folder.
2. Install the libraries with `pip install -r requirements.txt`.
3. Open `crossfit_games_analysis.ipynb` and run the cells.
4. For the Dash version, run `python crossfit_dashboard.py` and open http://127.0.0.1:8050.

The data is the CrossFit Games dataset from Maven Analytics ([download](https://maven-datasets.s3.amazonaws.com/CrossFit+Games/CrossFit+Games.zip)).
