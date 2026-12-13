// Mannequin coordinates in millimetres. Positive X is the patient's left.
export const regions = {
  头面: "头顶 前额 眉心 鼻梁 鼻尖 鼻部 口唇 口腔 下巴 后脑勺 后枕部 /太阳穴 /眉部 /眼睛 /上眼睑 /下眼睑 /耳朵 /耳后 /面颊 /下颌 /鼻翼",
  颈部: "咽喉 颈前 颈后 后颈正中 /颈侧 /颈肩交界",
  肩部: "肩前侧 肩外侧 肩后侧 肩峰 肩关节 锁骨 腋下",
  胸部: "胸口 胸骨中部 胸骨下端 /前胸 /胸外侧 /乳房 /肋部 /肋弓下",
  腹部: "上腹正中 脐周 肚脐 脐上 脐下 下腹正中 /上腹 /侧腹 /下腹 /腹股沟",
  背部: "上背正中 背部正中 /上背部 /肩胛骨 /肩胛骨内侧 /背部外侧",
  腰臀: "腰部正中 腰骶部 尾骨 /腰部 /腰侧 /臀部 /髋部",
  上臂: "上臂前侧 上臂内侧 上臂外侧 上臂后侧",
  肘部: "肘窝 肘尖 肘内侧 肘外侧",
  前臂: "前臂掌侧 前臂背侧 前臂内侧 前臂外侧",
  手腕: "手腕掌侧 手腕背侧 手腕内侧 手腕外侧",
  手部: "手掌 手背 虎口 掌心 拇指 食指 中指 无名指 小指 指尖",
  大腿: "大腿前侧 大腿后侧 大腿内侧 大腿外侧 大腿根部",
  膝部: "膝前侧 膝内侧 膝外侧 膝后侧 髌骨 膝盖上方 膝盖下方",
  小腿: "小腿前侧 小腿肚 小腿内侧 小腿外侧",
  脚踝: "内踝 外踝 脚踝前侧 跟腱",
  足部: "脚背 脚底 脚跟 脚趾 大脚趾 小脚趾 前脚掌 足弓 足内侧 足外侧",
};

export const paired = new Set(["肩部", "上臂", "肘部", "前臂", "手腕", "手部", "大腿", "膝部", "小腿", "脚踝", "足部"]);

export function choices(group, side) {
  if (!group) return [];
  return regions[group].split(" ").flatMap(name =>
    name.startsWith("/") ? ["左" + name.slice(1), "右" + name.slice(1)] : [side + name]
  );
}

// Heights and centre lines correspond to the lofts in scripts/build_body_mesh.py.
function face(x, y, z, side) {
  if (y > 1756 - .002*x*x) return "头顶";
  if (x > 70 && Math.hypot((y-1668)/32, (z+3)/19) < 1) return side + "耳朵";
  if (x > 56 && y < 1700 && z < -14) return side + "耳后";
  if (z < -26) return y > 1660 ? "后脑勺" : "后枕部";
  if (x > 53 && Math.hypot((x-73)/21,(y-1700)/43) < 1) return side + "太阳穴";
  if (y > 1708 - .006*(x-30)**2) return "前额";
  if (Math.hypot(x/14,(y-1694)/18) < 1) return "眉心";
  if (Math.hypot((x-31)/24,(y-1699+.006*(x-31)**2)/8) < 1) return side + "眉部";
  if (x < 11 && y > 1657 && y < 1685) return "鼻梁";
  if (Math.hypot(x/9,(y-1651)/9) < 1) return "鼻尖";
  if (x >= 7 && Math.hypot((x-12)/7,(y-1647)/8) < 1) return side + "鼻翼";
  if (x < 12 && y > 1640 && y < 1660) return "鼻部";
  const t = (x-31)/17;
  const lid = y-1680-3*t*t-1.2*t;
  if (Math.hypot(t/1.15,lid/11) < 1) {
    if (lid > 2) return side + "上眼睑";
    return side + (lid < -2 ? "下眼睑" : "眼睛");
  }
  if (Math.hypot(x/25,(y-1626)/10) < 1) return "口唇";
  if (Math.hypot(x/27,(y-1594)/23) < 1) return "下巴";
  return side + (y < 1613 + .18*x ? "下颌" : "面颊");
}

function arm(x, y, z) {
  if (y > 1350) {
    if (x > 138 && y > 1446) return ["肩部", "肩峰"];
    if (x < 144 && z > 20) return ["肩部", "锁骨"];
    if (x > 192) return ["肩部", "肩外侧"];
    return ["肩部", z > -12 ? "肩前侧" : "肩后侧"];
  }
  // Resolve the inner and outer edges relative to the axis of the bent arm.
  const offset = x - (230 + (1180-y)*0.25 - 6*Math.exp(-(((y-1390)/119)**2)));
  const front = z > (y > 1150 ? -9 : (1080-y)*0.1);
  const lateral = offset < 0 ? "内侧" : "外侧";
  if (y > 1210) {
    if (offset < -28 && y > 1300) return ["肩部", "腋下"];
    return ["上臂", "上臂" + (Math.abs(offset) > 29 ? lateral : front ? "前侧" : "后侧")];
  }
  if (y > 1126) return ["肘部", Math.abs(offset) > 25 ? "肘" + lateral : front ? "肘窝" : "肘尖"];
  if (y > 964) return ["前臂", "前臂" + (Math.abs(offset) > 25 ? lateral : front ? "掌侧" : "背侧")];
  if (y > 907) return ["手腕", "手腕" + (Math.abs(offset) > 19 ? lateral : front ? "掌侧" : "背侧")];
  const u = x-305-.24*(890-y);
  const v = z-23-.06*(890-y);
  if (u > 41 || (u > 29 && y > 825 && v > 10 && y < 868)) return ["手部", "拇指"];
  if (y < 829) {
    const spread = Math.min(1,(846-y)/95);
    const finger = Math.round((29+5*spread-u)/(20+5*spread));
    return ["手部", ["食指","中指","无名指","小指"][Math.max(0,Math.min(3,finger))]];
  }
  if (u > 24 && y < 851) return ["手部", "虎口"];
  if (v < 0) return ["手部", "手背"];
  return ["手部", Math.hypot(u/21,(y-856)/29) < 1 ? "掌心" : "手掌"];
}

function leg(x, y, z) {
  const offset = x - (y > 435 ? 84 : 89);
  const lateral = offset < 0 ? "内侧" : "外侧";
  if (y > 561) {
    if (y > 827 && x < 85) return ["大腿", "大腿根部"];
    const edge = Math.abs(offset) > Math.min(52, 35 + (y-561)*0.07);
    return ["大腿", "大腿" + (edge ? lateral : z > -7 ? "前侧" : "后侧")];
  }
  if (y > 437) {
    if (Math.abs(offset) > 30) return ["膝部", "膝" + lateral];
    if (z < -7) return ["膝部", "膝后侧"];
    if (y > 534) return ["膝部", "膝盖上方"];
    if (y < 469) return ["膝部", "膝盖下方"];
    return ["膝部", Math.hypot(offset/23, (y-501)/27) < 1 ? "髌骨" : "膝前侧"];
  }
  if (y > 133) {
    const edge = Math.abs(offset) > (y < 205 ? 23 : 36);
    return ["小腿", edge ? "小腿" + lateral : z > -35 ? "小腿前侧" : "小腿肚"];
  }
  if (y > 58 && (z < 14 || y > 85)) {
    if (Math.abs(offset) > 18) return ["脚踝", offset < 0 ? "内踝" : "外踝"];
    return ["脚踝", z < -42 ? "跟腱" : "脚踝前侧"];
  }
  if (y < 35 && z > 142 - Math.max(0,x-75)*.37) return ["足部", x < 70 ? "大脚趾" : x > 119 ? "小脚趾" : "脚趾"];
  if (z < -34) return ["足部", "脚跟"];
  if (y < 17) return ["足部", z > 68 ? "前脚掌" : offset < -12 ? "足弓" : "脚底"];
  return ["足部", Math.abs(offset) > 32 ? "足" + lateral : "脚背"];
}

function torso(x, y, z, side) {
  if (y > 1578 && (z > 45 || y > 1602 - .35*x)) return ["头面", face(x, y, z, side)];
  if (y > 1487 - Math.min(x, 105)*0.16) {
    if (x > 55) return ["颈部", side + "颈肩交界"];
    if (x > 33) return ["颈部", side + "颈侧"];
    if (z < 0) return ["颈部", x < 16 ? "后颈正中" : "颈后"];
    return ["颈部", y > 1520 ? "咽喉" : "颈前"];
  }
  if (y > 1200 && z < -10) {
    if (x < 23) return ["背部", y > 1340 ? "上背正中" : "背部正中"];
    if (y > 1405) return ["背部", side + "上背部"];
    return ["背部", side + (x < 56 ? "肩胛骨内侧" : x < 132 ? "肩胛骨" : "背部外侧")];
  }
  const rib = 1248 - 0.52*x;
  if (z >= -10 && y > rib - 24) {
    if (x < 30) return ["胸部", y > 1290 ? "胸骨中部" : "胸骨下端"];
    if (y < rib) return ["胸部", side + "肋弓下"];
    if (y < 1290) return ["胸部", side + "肋部"];
    if (x > 126) return ["胸部", side + "胸外侧"];
    return ["胸部", side + (Math.hypot(x-78,y-1340) < 38 ? "乳房" : "前胸")];
  }
  if (z >= -10 && y > 888 + x*0.32) {
    if (Math.hypot(x,y-1080) < 13) return ["腹部", "肚脐"];
    if (Math.hypot(x,y-1080) < 44) return ["腹部", "脐周"];
    if (y < 925 + x*0.32 && x > 34) return ["腹部", side + "腹股沟"];
    if (x < 43) {
      if (y > 1150) return ["腹部", "上腹正中"];
      if (y < 1000) return ["腹部", "下腹正中"];
      return ["腹部", y > 1080 ? "脐上" : "脐下"];
    }
    return ["腹部", side + (y > 1125 ? "上腹" : y < 1035 ? "下腹" : "侧腹")];
  }
  if (x > 125 && y < 1020) return ["腰臀", side + "髋部"];
  if (z > -10) return ["腹部", "下腹正中"];
  if (x < 26) return ["腰臀", y > 1010 ? "腰部正中" : y > 929 ? "腰骶部" : "尾骨"];
  return ["腰臀", side + (y < 1000 ? "臀部" : x > 99 ? "腰侧" : "腰部")];
}

export function locate({ x, y, z }) {
  // Invert the longitudinal landmarks in refine_body.py before classifying.
  const drop = 44*Math.min(1,Math.max(0,(Math.abs(x)-169)/30));
  if (y < 1310) y += Math.min(drop, (1310-y)*drop/(345+drop));
  if (y < 516) y *= 500/516;
  else if (y < 895) y = 500 + (y-516)*360/379;
  else if (y < 1103) y = 860 + (y-895)*220/208;
  else if (y < 1491) y = 1080 + (y-1103)*400/388;
  else if (y < 1547) y = 1480 + (y-1491)*67/56;
  if (y > 1547) z -= 12*Math.exp(-(((y-1650)/165)**2));
  y += 33 * Math.min(1, Math.max(0, (y - 1480) / 67));
  const direction = x > 0 ? "左" : "右";
  const distance = Math.abs(x);
  const armBoundary = y > 1370 ? 117 : Math.min(215, Math.max(156, 156 + (1300-y)*0.14));
  let result;
  if (y > 1414 && y < 1460 && distance > 26 && distance < 117 && z > 32) result = ["肩部","锁骨"];
  else if (y > 720 && distance > armBoundary) result = arm(distance, y, z);
  else if (y < 873 && (distance > 17 || y < 852)) result = leg(distance, y, z);
  else result = torso(distance, y, z, direction);
  const [group, label] = result;
  const side = paired.has(group) ? direction : "";
  return { group, side, area: side + group, detail: side + label };
}
