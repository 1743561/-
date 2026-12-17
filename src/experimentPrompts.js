// Static evaluation prompt data kept outside the host wiring monolith.
export const QUALITY_TASKS = [
  { id: 'pow2mod', prompt: 'Reply with only the final number, no explanation: What is 2^1000 mod 1000003?', expect: '510646' },
  { id: 'digits2p1000', prompt: 'Reply with only the final number, no explanation: What is the sum of the decimal digits of 2^1000?', expect: '1366' },
  { id: 'prime10000', prompt: 'Reply with only the final number, no explanation: What is the 10000th prime number?', expect: '104729' },
  { id: 'primes10000', prompt: 'Reply with only the final number, no explanation: How many prime numbers are there less than or equal to 10000?', expect: '1229' },
  { id: '17pow17', prompt: 'Reply with only the final number, no explanation: What is 17 to the power of 17?', expect: '827240261886336764177' },
]

export const CONFIDENCE_TASKS = [
  ['2+2', '4'], ['7*8', '56'], ['13*17', '221'], ['25*25', '625'], ['123+456', '579'],
  ['1000-37', '963'], ['12*12', '144'], ['81/9', '9'], ['2^10', '1024'], ['2^20', '1048576'],
  ['17^3', '4913'], ['2879*3461', '9964219'], ['2^100 mod 1000', '376'],
  ['digit sum of 2^100', '115'], ['50th prime', '229'], ['1000th prime', '7919'],
  ['10000th prime', '104729'], ['primes <= 100', '25'], ['primes <= 1000', '168'],
  ['3^20', '3486784401'], ['5^15', '30517578125'], ['2^32', '4294967296'],
  ['12!', '479001600'], ['10^10', '10000000000'], ['7!', '5040'], ['9^9', '387420489'],
  ['111*111', '12321'], ['999*999', '998001'], ['days in a leap year', '366'],
  ['minutes in a day', '1440'], ['seconds in a day', '86400'], ['sqrt(1444)', '38'],
]

export const INNOVATION_BASE = '请为「给一个命令行工具加离线缓存」提出 5 个方案。每个方案一行，用 1. 2. 3. 4. 5. 编号，只写方案，不要解释。'
export const INNOVATION_ENHANCED = '请为「给一个命令行工具加离线缓存」提出 5 个差异尽量大的方案。要求：先发散 5 个方向（尽量覆盖不同的存储介质、失效策略、并发模型），再收敛成 5 条方案；每条一行、带编号，只写方案，不要解释。'
