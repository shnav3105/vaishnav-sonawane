# DECISIONS

## 1. The visit

I would prioritise S04 because its temperature readings have been getting increasingly inaccurate, especially during sunny hours. The first thing I would do is place a reliable thermometer in a shaded spot next to the existing shield at midday and compare both readings with the logger. After that, I would inspect the radiation shield for damaged paint, stuck slats or any contact with the post that was repainted on 15 March. If the shield is causing the heating, I would repair or replace it and check the readings again. I would not choose S03 as the first priority because its problem is limited to an 80-hour stuck period and a few individual error readings, which can simply be excluded. S04 is a bigger concern because the temperature bias has continued for around four weeks and is still increasing, so correcting it is more urgent.

## 2. My least certain call

I would exclude S04's temperature readings from around 14 March because the readings started getting unusually high during sunny hours. The red line in the report moves away from the other stations, while the night readings remain almost unchanged. This could be related to the shield heating up in sunlight, especially since the maintenance log mentions that its supporting post was repainted on 15 March. However, the comparison is based on stations at different elevations, so the height correction might also affect the results, and the exact starting date is only an estimate. To be sure, I would take a reading with a separate thermometer in a shaded spot next to the shield at midday and compare the two values. Thats what's happening

## 3. Where the AI was wrong

1. S04 Temperature Detection

In the first attempt, the AI identified 7 April as the starting date for the S04 temperature issue. This looked reasonable because the readings were clearly getting higher, but it didn't match the maintenance log, which mentioned repainting on 15 March. When I checked the weekly temperature values, I noticed the bias was already present in mid-March. After changing the detection method to account for a gradual increase with sunshine, the start date was identified as 14 March instead.

2. S07 Wind Speed Change

The AI initially suggested 26 March at 01:40 as the time of the wind speed change. Another attempt even gave 10 April at 05:50. Both results looked like valid timestamps, but they didn't match the actual drop in the readings around midday on 26 March. I cross-checked the data with the maintenance log, which confirmed that the anemometer was replaced on 26 March. This helped me realise that the AI's detection was incorrect.

## 4. Next year

## 5. By hand


S04 is located at 105.146° W. When I divide this by 15, I get around 7.01 hours, which is roughly 7 hours and 1 minute.

Since S04 is west of Greenwich, solar noon will happen later than 12:00 UTC. So, adding 7 hours and 1 minute gives us 19:01 UTC.

The Equation of Time adds another 7 minutes on 20 March, bringing the final estimated solar noon to 19:08 UTC.

The sunshine readings should reach their highest point around this time. By comparing this peak with the logger's recorded time, we can identify if its clock is incorrect, like in the case of S06.