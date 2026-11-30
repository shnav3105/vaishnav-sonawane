# DECISIONS

## 1. The visit

I would prioritise S04 because its temperature readings have been getting increasingly inaccurate, especially during sunny hours. The first thing I would do is place a reliable thermometer in a shaded spot next to the existing shield at midday and compare both readings with the logger. After that, I would inspect the radiation shield for paint on its slats or bracket, stuck slats or any contact with the post that was repainted on 15 March. If the shield is causing the heating, I would repair or replace it and check the readings again. I would not choose S03 as the first priority because its problem is limited to an 80-hour stuck period and a few individual error readings, which can simply be excluded. S03's bad readings can be removed in software, but S04's temperature bias keeps growing and cannot be reliably corrected with a fixed adjustment, so it needs more urgent attention.

## 2. My least certain call

I would exclude S04's sunny-hour temperature readings (GHI above 100 W/m²) from around 14 March because the readings started getting unusually high during sunny hours. The red line in the report moves away from the other stations, while the night readings remain almost unchanged. This could be related to the shield heating up in sunlight, especially since the maintenance log mentions that its supporting post was repainted on 15 March. However, the comparison is based on stations at different elevations, so the height correction might also affect the results, and the exact starting date is only an estimate. To be sure, I would take a reading with a separate thermometer in a shaded spot next to the shield at midday and compare the two values.

## 3. Where the AI was wrong

1. S04 Temperature Detection

In the first attempt, the AI identified 7 April as the starting date for the S04 temperature issue. This looked reasonable because the readings were clearly getting higher, but it did not match the maintenance log, which mentioned repainting on 15 March. The mismatch became clear when the result was compared with the maintenance log and the weekly temperature values, which showed that the bias was already present in mid-March. After changing the detection method to account for a gradual increase with sunshine, the AI identified 14 March as the starting date instead.

2. S07 Wind Speed Change

The AI initially suggested 26 March at 01:40 as the time of the wind speed change. Another attempt even gave 10 April at 05:50. Both results looked like valid timestamps, but they did not match the drop in the readings around midday on 26 March. When the suggested times were compared with the data and maintenance log, it became clear that the 10 April result was incorrect because the anemometer had actually been replaced on 26 March. This showed that the AI's detection was not always reliable.

## 4. Next year

1. What I would change:

I would rank flags based on how serious the issue is, how much data it affects and whether it is still happening. I would also combine repeated flags from the same fault into one report. Instead of comparing a station with the entire network, I would compare it with its five nearest stations to get more relevant results. For example, S04 has both a temperature issue and a rain gauge issue, so both could be included in one report for a single technician visit.

2. What I would drop:

I would reduce single-reading alerts and checks that cannot be properly verified, as they could create too many unnecessary warnings. For example, S03's individual -40 and 85 readings can be handled through simple error-code rules instead of sending separate alerts.

3. What I would never automate:

I would not allow the system to automatically apply major corrections or exclude an entire station without human approval. For example, the S07 wind speed correction factor of 4.0 should be checked by a technician first. A wrong automatic correction could affect thousands of readings without anyone noticing.

## 5. By hand

S04 is located at 105.146° W. When I divide this by 15, I get around 7.01 hours, which is roughly 7 hours and 1 minute.

Since S04 is west of Greenwich, solar noon will happen later than 12:00 UTC. So, adding 7 hours and 1 minute gives us 19:01 UTC.

The Equation of Time adds another 7 minutes on 20 March, bringing the final estimated solar noon to 19:08 UTC.

The sunshine readings should reach their highest point around this time. By comparing this peak with the logger's recorded time, we can identify if its clock is incorrect, like in the case of S06.